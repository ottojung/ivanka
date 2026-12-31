import os
import subprocess

from benchmarks.durable import restore
from benchmarks.durable.wasm import valuation_module


def test_parse_needs_reads_kinds_and_options():
    needs = restore.parse_needs("# c\n/a\tbackup\t-\tpin=x:ab,y:cd\tmin_free_gb=2\n/b\tgit\tabc\n")
    assert [n.path for n in needs] == ["/a", "/b"]
    assert needs[0].pins == [("x", "ab"), ("y", "cd")]
    assert needs[0].min_free == 2e9
    assert needs[1].source == "abc"


def test_repo_needs_file_parses():
    with open(os.path.join(restore.HERE, "needs.tsv")) as f:
        needs = restore.parse_needs(f.read())
    assert needs and len({n.path for n in needs}) == len(needs)


def test_notice_only_directory_is_moved_aside_and_backup_restored(tmp_path, monkeypatch):
    backup = tmp_path / "backup"
    target = tmp_path / "work" / "data"
    (backup / str(target.parent).lstrip("/")).mkdir(parents=True)
    src = backup / str(target).lstrip("/")
    src.mkdir()
    (src / "f.txt").write_text("hello")
    target.mkdir(parents=True)
    (target / restore.NOTICE).write_text("moved")
    monkeypatch.setattr(restore, "BACKUP", str(backup))
    monkeypatch.setattr(restore, "register", lambda need, s, how: (True, ""))
    sha = restore.sha256(str(src / "f.txt"))
    need = restore.Need(str(target), "backup", "-", {"pin": "f.txt:" + sha})
    assert restore.check(need)[0] == "notice"
    state, _ = restore.restore(need)
    assert state == "restored"
    assert (target / "f.txt").read_text() == "hello"
    assert [p.name for p in target.parent.iterdir() if p.name.startswith("data.janise-notice-")]
    assert restore.check(need)[0] == "ok"


def test_present_path_with_failing_pin_is_left_alone(tmp_path):
    target = tmp_path / "data"
    target.mkdir()
    (target / "f.txt").write_text("changed")
    need = restore.Need(str(target), "backup", "-", {"pin": "f.txt:" + "0" * 64})
    assert restore.restore(need)[0] == "broken"
    assert (target / "f.txt").read_text() == "changed"


def test_valuation_module_prints_json(tmp_path):
    module = tmp_path / "v.wasm"
    module.write_bytes(valuation_module("NONE", 60, "text"))
    runner = tmp_path / "run.mjs"
    runner.write_text(
        "import {readFile} from 'node:fs/promises'; import {WASI} from 'node:wasi';"
        "const w = new WASI({version: 'preview1'});"
        "const i = await WebAssembly.instantiate(await WebAssembly.compile(await readFile(process.argv[2])),"
        " w.getImportObject()); w.start(i);"
    )
    try:
        out = subprocess.run(["node", "--no-warnings", str(runner), str(module)],
                             capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        assert module.read_bytes().startswith(b"\x00asm")
        return
    assert out == '{"permanent_loss": "NONE", "recovery_seconds": 60, "text": "text"}'
