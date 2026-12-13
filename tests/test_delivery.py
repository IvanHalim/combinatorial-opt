import csv
import gzip
import json
import re
import subprocess
import sys
from threading import Thread
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import pytest
from combinatorial_opt.experiment import run_experiment
from combinatorial_opt.problems import TSP, demo_problem
from combinatorial_opt.io import save_bundle, export_csv, load_instance, load_bundle
from combinatorial_opt.report import render_dashboard
from combinatorial_opt.server import make_server


def test_roundtrip_exports_and_html_boundary(tmp_path):
    p = TSP(((0,0),(1,0),(1,1)), '</script><script>window.injected=true</script>')
    case = run_experiment(p, 9, [0,1])
    out = save_bundle([case], tmp_path/'nested/results.json')
    assert json.loads(out.read_text())['cases'][0]['instance_sha256'] == case['instance_sha256']
    csv_path = export_csv([case], tmp_path/'runs.csv')
    rows = list(csv.DictReader(csv_path.open()))
    assert len(rows) == len(case['runs'])
    html = render_dashboard([case])
    assert p.name not in html
    data = re.search(r'<script id="experiment-data" type="application/json">(.*?)</script>',html,re.S).group(1)
    assert json.loads(data)['cases'][0]['instance']['name'] == p.name
    instance_path = tmp_path/'instance.json'
    instance_path.write_text(json.dumps(p.to_dict()))
    assert load_instance(instance_path).evaluate([0,1,2]) == p.evaluate([0,1,2])


@pytest.fixture
def server():
    case = run_experiment(demo_problem('tsp',5), 15, [0])
    server = make_server([case], 0)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f'http://127.0.0.1:{server.server_port}'
    server.shutdown(); server.server_close(); thread.join(timeout=3)


def post(base, data, origin=None):
    headers = {'Content-Type':'application/json'}
    if origin: headers['Origin']=origin
    return urlopen(Request(base+'/api/run', data=json.dumps(data).encode(), headers=headers),timeout=20)


def test_http_routes_and_compute(server):
    assert json.load(urlopen(server+'/api/health'))['status']=='ok'
    assert 'LOCAL EXPERIMENT APP' in urlopen(server).read().decode()
    result = json.load(post(server, dict(kind='knapsack',size=8,budget=15,seeds=[3]),server))
    assert result['instance']['kind']=='knapsack'
    assert result['reference']['kind']=='optimum'
    assert all(r['evaluations'] <= 15 for r in result['runs'])


@pytest.mark.parametrize('data', [[], {'kind':'x'}, {'size':1000}, {'budget':5001}, {'seeds':[]}, {'seeds':[True]}, {'instance_seed':-2}])
def test_http_rejects_invalid_parameters(server,data):
    with pytest.raises(HTTPError) as error: post(server,data)
    assert error.value.code==400


def test_http_origin_and_missing_route(server):
    with pytest.raises(HTTPError) as error: post(server,{},'https://example.org')
    assert error.value.code==403
    with pytest.raises(HTTPError) as error: urlopen(server+'/not-found')
    assert error.value.code==404


def test_cli_custom_instance(tmp_path):
    path = tmp_path/'allocation.json'
    path.write_text(json.dumps(demo_problem('knapsack',8).to_dict()))
    out = tmp_path/'results'
    result = subprocess.run([sys.executable,'-m','combinatorial_opt','benchmark','--instance',str(path),'--seeds','0,1','--budget','20','--out',str(out)], capture_output=True,text=True)
    assert result.returncode==0,result.stderr
    assert all((out/name).is_file() for name in ['results.json','runs.csv','dashboard.html'])
    assert len(json.loads((out/'results.json').read_text())['cases'])==1


def test_cli_renders_compressed_bundles_and_rejects_empty_cases(tmp_path):
    case = run_experiment(demo_problem('knapsack', 5), 10, [0])
    saved = tmp_path/'study.json.gz'
    with gzip.open(saved, 'wt', encoding='utf-8') as f:
        json.dump(dict(schema_version=2,cases=[case]), f)
    page = tmp_path/'index.html'
    subprocess.run([sys.executable,'-m','combinatorial_opt','report',str(saved),'--out',str(page)],check=True)
    assert case['instance_sha256'] in page.read_text()
    with gzip.open(saved, 'wt', encoding='utf-8') as f:
        json.dump(dict(cases=[]), f)
    with pytest.raises(ValueError,match="nonempty"):
        load_bundle(saved)
