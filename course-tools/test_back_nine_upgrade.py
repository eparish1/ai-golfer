"""Exercise the Mac script contract without pretending to run Unreal."""
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

ROOT=Path(__file__).resolve().parents[1]
UPGRADE="bash scripts/setup-back-nine.sh --smooth --upgrade"


@pytest.fixture
def fixture(tmp_path):
    scripts=tmp_path/"scripts"
    scripts.mkdir()
    for name in ("setup-back-nine.sh","setup-hole12.sh"):
        shutil.copyfile(ROOT/"scripts"/name,scripts/name)
    run=scripts/"run-unreal-hole12.sh"
    run.write_text("""#!/bin/bash
set -eu
echo "editor ${AIGOLFER_FULL_BACK_NINE_UPGRADE:-0} $* $AIGOLFER_MAP_TARGET" >> "$PLAN"
if [[ "${FAKE_FAIL:-0}" == 0 ]]; then echo "$AIGOLFER_MAP_TARGET" > "$AIGOLFER_SETUP_MARKER"; fi
""")
    mock=tmp_path/"mock-python"
    mock.write_text("""#!/bin/bash
set -eu
if [[ "$1" == "-" ]]; then exec python3 "$@"; fi
echo "$1" >> "$PLAN"
""")
    mock.chmod(0o755)
    mapdir=tmp_path/"unreal/Content/Maps"
    mapdir.mkdir(parents=True)
    mapfile=mapdir/"AugustaBackNineSmooth.umap"
    mapfile.write_bytes(b"old map")
    data=tmp_path/"data/unreal/back-nine-smooth"
    data.mkdir(parents=True)
    manifest=data/"landscape.json"
    manifest.write_text(json.dumps({"course_id":"augusta-back-nine","terrain_interpolation":"monotone-cubic"}))
    log=tmp_path/"plan"
    env=dict(os.environ,PYTHON_BIN=str(mock),PLAN=str(log),AIGOLFER_SKIP_AMBIENCE="0")
    def launch(cmd=UPGRADE,**extra):
        return subprocess.run(cmd.split(),cwd=tmp_path,env=dict(env,**extra),
                              capture_output=True,text=True,check=False)
    return tmp_path,launch,mapfile,manifest,log


def test_update_installs_every_pass_once_through_existing_entry_point(fixture):
    root,launch,mapfile,_,log=fixture
    r=launch("bash scripts/setup-hole12.sh --back-nine --smooth --update")
    assert r.returncode==0, r.stderr
    *prep,editor=log.read_text().splitlines()
    assert prep==["course-tools/detail_camellia.py","course-tools/detail_back_nine.py",
                  "course-tools/detail_grandstands.py","course-tools/export_play_surface.py",
                  "course-tools/build_ambience.py"]
    assert editor.startswith("editor 1 ") and editor.endswith("/Game/Maps/AugustaBackNineSmooth")
    assert "place_back_nine_details.py" in editor
    files=list((root/"failed_maps").glob("*/*.umap"))
    assert len(files)==1 and files[0].read_bytes()==mapfile.read_bytes()==b"old map"


def test_wrong_export_variant_stops_before_editor_or_backup(fixture):
    root,launch,_,manifest,log=fixture
    manifest.write_text(json.dumps({"course_id":"augusta-back-nine","terrain_interpolation":"bilinear"}))
    r=launch()
    assert r.returncode!=0 and "does not match" in r.stderr
    assert not log.exists() and not (root/"failed_maps").exists()


def test_missing_editor_confirmation_does_not_claim_success(fixture):
    root,launch,mapfile,_,_=fixture
    r=launch(FAKE_FAIL="1")
    assert r.returncode!=0 and "did not confirm" in r.stderr
    assert mapfile.read_bytes()==next((root/"failed_maps").glob("*/*.umap")).read_bytes()


def test_afternoon_update_needs_no_baked_data(fixture):
    root, launch, mapfile, manifest, log = fixture
    manifest.unlink()
    r = launch("bash scripts/setup-back-nine.sh --smooth --afternoon")
    assert r.returncode == 0, r.stderr
    editor, = log.read_text().splitlines()
    assert "back_nine_afternoon.py" in editor and editor.endswith("/Game/Maps/AugustaBackNineSmooth")
    backup, = (root/"failed_maps").glob("*/*.umap")
    assert backup.read_bytes() == mapfile.read_bytes() == b"old map"
