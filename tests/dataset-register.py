"""Exercise registration on isolated data with source or installed tools."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace

tools = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "workflow_tools"
sys.path.insert(0, str(tools.resolve()))
import datasets

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    data = root / "panel.csv"
    reg = root / "data-register.json"
    ws = SimpleNamespace(research=root, mounts={}, source=lambda name:root/name)
    ops = dict(operations={"clean":dict(outputs=["panel.csv"], components={})})
    field = dict(type="integer", units="USD squared", nullable=False,
                 description="Squared income", use="planned_use", consumer="next model")
    item = dict(root="research", path="panel.csv", producer="clean",
                primary_key=["id"], fields={"id":dict(field, use="published_field",
                description="Person ID", units="identifier"), "income_sq":field})
    def audit(items):
        reg.write_text(json.dumps(dict(version=1, datasets=items)))
        return datasets.audit(ws, ops)
    assert not datasets.audit(ws, ops)["complete"]
    assert audit({})["missing"] == ["panel.csv"]
    data.write_text("id,income_sq\n1,4\n")
    report = audit({"panel":item})
    assert report["complete"] and report["planned_use"]["panel"]["income_sq"] == "next model", report
    for bad in [dict(producer="other"), dict(path="../panel.csv"), dict(fields={}),
                dict(primary_key=["unknown"]), dict(root="private")]:
        assert not audit({"panel":dict(item, **bad)})["complete"]
    assert not audit({"panel":item, "alias":item})["complete"]
    for bad in ["1,\n","1,4\n1,9\n", "2,no\n","1,4,3\n"]:
        data.write_text("id,income_sq\n"+bad)
        assert not audit({"panel":item})["complete"]
    data.write_text("id,square\n1,4\n")
    assert not audit({"panel":item})["complete"]
    data.write_text("id,income_sq\n1,4\n")
    field["consumer"] = ""
    assert not audit({"panel":item})["complete"]
    field["consumer"] = "model"
    audit({"panel":item})
    shutil.copyfile(tools/"data_paths.py", root/"data_paths.py")
    subprocess.run([sys.executable, "-B", "-E", "-S", "-c", """
from data_paths import data_path, resolve
from pathlib import Path
root = Path.cwd()
assert data_path('panel', {}, producer='clean') == root/'panel.csv'
for key, producer in [('unknown', None), ('panel','wrong')]:
    try: data_path(key, {}, producer=producer)
    except ValueError: continue
    raise AssertionError(key)
(root/'link').symlink_to(root/'panel.csv')
for name in ['link', '../x', '/tmp/x', '.Git/config', 'https://example.org/x']:
    try: resolve('raw', dict(root='research',path=name), root, {})
    except ValueError: continue
    raise AssertionError(name)
item = dict(root='raw',path='panel.csv',producer='clean')
assert resolve('panel',item,root,{'raw':(root,'input')}) == root/'panel.csv'
try: resolve('panel',item,root,{'raw':(root,'input')},'clean')
except ValueError: pass
else: raise AssertionError('raw write')
"""], cwd=root, check=True)
    print("PASS standalone resolution, unsafe paths, raw protection, planned uses, producers and schema drift")
