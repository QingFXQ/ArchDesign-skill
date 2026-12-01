#!/usr/bin/env python3
"""Ingest a reviewed local Markdown case into both retrieval indexes."""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


RAG_ROOT = Path(__file__).resolve().parents[1]
INDEX_PATHS = (RAG_ROOT / "index" / "cases.json", RAG_ROOT / "index" / "semantic-sections.json")


class CorpusBusyError(RuntimeError):
    """Another ingestion is already changing this corpus."""


@contextlib.contextmanager
def _corpus_lock():
    corpus_key = os.path.normcase(str((RAG_ROOT / "cases").resolve()))
    lock_name = hashlib.sha256(corpus_key.encode("utf-8")).hexdigest() + ".lock"
    lock_dir = Path(tempfile.gettempdir()) / "architecture-case-rag-locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    with (lock_dir / lock_name).open("a+b") as lock_file:
        lock_file.seek(0, os.SEEK_END)
        if lock_file.tell() == 0:
            lock_file.write(b"\0")
            lock_file.flush()
        lock_file.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(lock_file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise CorpusBusyError("已有入库任务正在更新此案例库") from exc
        try:
            yield
        finally:
            lock_file.seek(0)
            if os.name == "nt":
                msvcrt.locking(lock_file.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _load_index_parser():
    """Load the same frontmatter parser used by build_index.py for preflight."""
    parser_path = RAG_ROOT / "scripts" / "build_index.py"
    spec = importlib.util.spec_from_file_location("architecture_case_build_index", parser_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"无法加载案例索引解析器：{parser_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _preflight_case_id(source: Path, destination: Path) -> None:
    """Reject duplicate IDs before the candidate is copied into the corpus."""
    index_parser = _load_index_parser()
    candidate_data, _ = index_parser.parse_frontmatter(source.read_text(encoding="utf-8"), str(source))
    if not candidate_data.get("id"):
        raise index_parser.FrontmatterError(f"{source}：缺少必填字段 id")
    candidate_id = str(candidate_data["id"])
    same_file = source.resolve() == destination.resolve()

    for case_path in sorted((RAG_ROOT / "cases").glob("*.md"), key=lambda path: path.name.casefold()):
        if same_file and case_path.resolve() == destination.resolve():
            continue
        record = index_parser.parse_case(case_path, RAG_ROOT)
        existing_id = str(record["id"])
        if existing_id == candidate_id:
            raise index_parser.FrontmatterError(
                f"重复案例 id {candidate_id!r}：{case_path.relative_to(RAG_ROOT).as_posix()} 与 {source.name}"
            )


def _snapshot_indexes(skip_semantic):
    paths = INDEX_PATHS[:1] if skip_semantic else INDEX_PATHS
    return {path: path.read_bytes() if path.exists() else None for path in paths}


def _restore_indexes(snapshots) -> None:
    for path, contents in snapshots.items():
        if contents is None:
            path.unlink(missing_ok=True)
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as temporary:
                temporary_path = Path(temporary.name)
                temporary.write(contents)
            os.replace(temporary_path, path)
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)


def _rollback(snapshots, destination: Path, created_destination: bool) -> None:
    try:
        _restore_indexes(snapshots)
    finally:
        if created_destination:
            destination.unlink(missing_ok=True)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="入库一个已结构化、已核实的 Architecture Case Markdown")
    parser.add_argument("case", type=Path, help="已按模板整理的 Markdown")
    parser.add_argument("--skip-semantic", action="store_true", help="只重建 metadata index")
    args = parser.parse_args(argv)
    validation = [sys.executable, str(RAG_ROOT / "scripts" / "validate_case.py"), str(args.case)]
    if subprocess.run(validation, check=False).returncode:
        return 1
    try:
        with _corpus_lock():
            return _ingest_validated_case(args)
    except CorpusBusyError as exc:
        print(f"入库繁忙：{exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"入库失败：{exc}", file=sys.stderr)
        return 1


def _ingest_validated_case(args) -> int:
    destination = RAG_ROOT / "cases" / args.case.name
    same_file = args.case.resolve() == destination.resolve()
    try:
        _preflight_case_id(args.case, destination)
    except (OSError, ValueError, ImportError) as exc:
        print(f"入库预检失败：{exc}", file=sys.stderr)
        return 1

    try:
        snapshots = _snapshot_indexes(args.skip_semantic)
    except OSError as exc:
        print(f"无法备份现有索引：{exc}", file=sys.stderr)
        return 1
    created_destination = False
    if not same_file:
        try:
            # Exclusive creation prevents a concurrent ingest from being overwritten.
            with args.case.open("rb") as source, destination.open("xb") as target:
                created_destination = True
                shutil.copyfileobj(source, target)
            shutil.copystat(args.case, destination)
        except FileExistsError:
            print(f"拒绝覆盖已有案例：{destination}", file=sys.stderr)
            return 1
        except OSError as exc:
            if created_destination:
                destination.unlink(missing_ok=True)
            print(f"复制案例失败：{exc}", file=sys.stderr)
            return 1

    commands = [[sys.executable, str(RAG_ROOT / "scripts" / "build_index.py")]]
    if not args.skip_semantic:
        commands.append([sys.executable, str(RAG_ROOT / "scripts" / "build_semantic_index.py")])
    try:
        for command in commands:
            subprocess.run(command, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        try:
            _rollback(snapshots, destination, created_destination)
        except OSError as rollback_exc:
            print(f"索引回滚失败：{rollback_exc}", file=sys.stderr)
        print(f"索引构建失败：{exc}", file=sys.stderr)
        return 1
    print(f"已入库：{destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
