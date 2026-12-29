from pathlib import Path
import subprocess, json, re, shutil, os
os.chdir(Path(__file__).resolve().parent)
def run(*args,code=None):
    subprocess.run(args,input=code,text=True,check=True)
for path in [*Path('backend').glob('*.py'),*Path('scripts').glob('*.py')]:
    compile(path.read_text(),str(path),'exec')
for path in [Path('install-multi.sh'),*Path('scripts').glob('*.sh')]:
    run('bash','-n',str(path))
    for label,script in re.findall(r"<<'(PY\w*)'\n(.*?)\n\1\n",path.read_text(),re.S):
        compile(script,label,'exec')
it,en=[json.loads(Path('frontend/lang/'+lang+'.json').read_text()) for lang in ('it','en')]
if it.keys()!=en.keys(): raise ValueError('Translation keys')
if shutil.which('node'):
    for path in Path().glob('*/*.html'):
        for script in re.findall(r'<script[^>]*>(.*?)</script>',path.read_text(),re.S|re.I):
            run('node','--check',code=script)
else: print('JavaScript skipped (node missing)')
print('Static checks OK')
import ast,configparser
cfg=configparser.ConfigParser(interpolation=None)
cfg.read('config/dashboard.ini.example')
for node in ast.walk(ast.parse(Path('backend/multi.py').read_text())):
    if isinstance(node,ast.Assign) and getattr(node.targets[0],'id','')=='required' and isinstance(node.value,ast.Dict):
        for section,keys in ast.literal_eval(node.value).items():
            for key in keys: cfg.get(section,key)
print('Multi template OK')
