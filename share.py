import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlparse

name = 'vllm-ascend-a2-openeuler-arm64-20261207-r246.tar'
root = Path(os.environ['RUNNER_TEMP'])
archive = root / name
reply = root / 'share-response.json'
res = subprocess.run(['curl','-sS','--fail','--connect-timeout','20','--max-time','600',
    '-o',str(reply),'-F','file=@'+str(archive)+';type=application/x-tar',
    'https://upload.gofile.io/uploadfile'])
if res.returncode:
    sys.exit(1)
data = json.loads(reply.read_text())
assert data['status'] == 'ok'
info = data['data']
url = info['downloadPage']
assert urlparse(url).hostname == 'gofile.io' and url.startswith('https://gofile.io/d/')
assert info.get('fileName',info.get('name',name)) == name
if 'size' in info:
    assert int(info['size']) == archive.stat().st_size
if info.get('md5'):
    with archive.open('rb') as f:
        assert hashlib.file_digest(f,'md5').hexdigest().lower() == info['md5'].lower()
print('Public download page:',url)
with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:
    f.write(f'[Download the verified A2 r246 tar]({url})\n')

