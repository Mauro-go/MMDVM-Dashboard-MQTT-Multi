"""Local installation and maintenance. No MQTT commands."""
import configparser, fcntl, json, os, re, shutil, sqlite3, subprocess, sys, tempfile, time
from pathlib import Path
from getpass import getpass

SRC = Path(__file__).resolve().parent
APP = Path('/opt/mmdvm-agent')
STATE = Path('/var/lib/mmdvm-agent')
BACK = Path('/var/backups/mmdvm-agent')
SERVICE = 'mmdvm-agent.service'
UNIT = Path('/etc/systemd/system') / SERVICE
MODULES = """agent gateway_monitor m17_monitor nxdn_monitor mobile_agent_executor
mobile_agent_guard mobile_agent_protocol mobile_agent_receiver mobile_agent_worker
mobile_commands mobile_mqtt system_commands system_control system_executor
system_protocol system_receiver system_worker detect-mmdvm-config setup_agent""".split()
FILES = [x+'.py' for x in MODULES]+['VERSION']
def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def ini(path):
    c=configparser.ConfigParser(interpolation=None, strict=False)
    with Path(path).open(encoding='utf-8-sig') as f:
        c.read_file(f)
    require(c.get('General','Callsign',fallback='').strip(),'[General] Callsign')
    return c

def validate(d, brokers):
    from system_protocol import topics, NODE_ID
    require(NODE_ID.fullmatch(d['node_id']), 'node_id')
    topics(d['topic_prefix'])
    require(type(d['interval_seconds']) is int and d['interval_seconds']>=5,'interval_seconds')
    for key in ('control_enabled','system_control_enabled','reboot_enabled'):
        require(type(d.get(key,False)) is bool,key)
    c=ini(d['mmdvm_ini'])
    required=['broker_settings_file']
    if d.get('control_enabled'):
        required.append('mmdvm_broker_settings_file')
        base=d['mmdvm_topic_base']
        topics(base)
        require(c.get('MQTT','Name',fallback='')==base,'[MQTT] Name != mmdvm_topic_base')
        require(c.getboolean('Remote Control','Enable',fallback=False),'[Remote Control] Enable=1')
    if d.get('system_control_enabled'):
        required.append('system_broker_settings_file')
    for k in required:
        b=brokers(k)
        require(b['host'].strip() and 1<=int(b['port'])<=65535 and type(b['tls']) is bool,k)
        if k=='system_broker_settings_file':
            require(b['tls'] and b.get('username') and b.get('password'),'System MQTT requires TLS + login')
        if b['tls']:
            import ssl
            ssl.create_default_context(cafile=b.get('ca_file') or None)

def check():
    import agent, system_control, mobile_agent_executor, mobile_agent_receiver, mobile_agent_worker
    d,b=agent.load_settings(APP/'agent.json')
    validate(d,lambda k:json.loads(Path(d[k]).read_text()))
    agent.radio_config(d)
    agent.make_client(d,b)
    print('OK',agent.VERSION)

def wizard():
    en=input('Lingua / Language [it/en] (it) ').lower()=='en'
    def ask(it,eng,default=''):
        return input((eng if en else it)+' ['+str(default)+'] ').strip() or default
    def yes(it,eng):
        return ask(it,eng,'n').lower() in ('y','s','yes','si','sì')
    detect=subprocess.run([sys.executable,str(SRC/'detect-mmdvm-config.py')],capture_output=True,text=True)
    path=Path(ask('Percorso INI','INI path',detect.stdout.strip() or '/etc/MMDVM.ini')).resolve()
    c=ini(path)
    node=ask('Nodo','Node ID',c['General']['Callsign'])
    d=dict(node_id=node,topic_prefix=ask('Prefisso Agent','Agent prefix','mmdvm/'+node+'/agent/v1'),
           interval_seconds=int(ask('Intervallo (s)','Interval (s)',10)),mmdvm_ini=str(path),
           control_enabled=yes('Comandi radio via Agent?','Radio control via Agent?'),
           system_control_enabled=yes('Gestione servizi TLS?','Service control over TLS?'))
    d['reboot_enabled']=d['system_control_enabled'] and yes('Permetti riavvio macchina?','Allow machine reboot?')
    configs={}
    def broker(k,name):
        print(name)
        tls=k=='system_broker_settings_file' or yes('Usare TLS?','Use TLS?')
        b=dict(host=ask('Indirizzo','Broker host'),port=int(ask('Porta','Port',8883 if tls else 1883)),
               tls=tls,username=ask('Utente','Username'))
        b['password']=getpass('Password: ') if b['username'] else ''
        if tls:
            ca=ask('File CA (vuoto per CA di sistema)','CA file (blank for system trust)')
            if ca: b['ca_file']=str(Path(ca).resolve())
        configs[name]=b
        d[k]=str(APP/name)
    broker('broker_settings_file','broker.json')
    if d['control_enabled']:
        d['mmdvm_topic_base']=c.get('MQTT','Name',fallback='')
        broker('mmdvm_broker_settings_file','mmdvm-broker.json')
    if d['system_control_enabled']:
        broker('system_broker_settings_file','system-broker.json')
    validate(d,lambda k:configs[Path(d[k]).name])
    print(json.dumps(d,indent=2))
    require(yes('Installare e avviare Agent?','Install and start Agent?'),'Cancelled')
    configs['agent.json']=d
    return configs

def ctl(*args,optional=False):
    return subprocess.run(['systemctl',*args],check=not optional,timeout=60).returncode==0

def atomic(source,target):
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staged=Path(tmp)/target.name
        shutil.copyfile(source,staged)
        staged.chmod(0o644)
        staged.replace(target)

def start():
    ctl('daemon-reload')
    ctl('start',SERVICE)
    time.sleep(5)
    ctl('is-active','--quiet',SERVICE)

def restore(saved):
    require((saved/'ready').is_file() and (saved/SERVICE).is_file() and (saved/'agent.py').is_file(),'Incomplete backup')
    ctl('stop',SERVICE)
    for name in FILES:
        if (saved/name).exists():
            atomic(saved/name,APP/name)
        else:
            (APP/name).unlink(missing_ok=True)
    atomic(saved/SERVICE,UNIT)
    if (saved/'running').exists():
        start()
    else:
        ctl('daemon-reload')

def migrate():
    STATE.mkdir(mode=0o700,parents=True,exist_ok=True)
    for name in ['system-control.sqlite3','mobile-control.sqlite3']:
        old,new=APP/name,STATE/name
        if old.is_file() and not new.exists():
            with tempfile.TemporaryDirectory(dir=STATE) as tmp:
                out=Path(tmp)/name
                with sqlite3.connect(old.as_uri()+'?mode=ro',uri=True) as src,sqlite3.connect(out) as dst:
                    src.backup(dst)
                out.replace(new)

def deploy(action):
    fresh=action=='install'
    require(not APP.is_symlink() and not UNIT.is_symlink(),'Unexpected symbolic link')
    if fresh:
        require(not APP.exists() and not UNIT.exists() and not STATE.exists() and
                not ctl('cat','--quiet',SERVICE,optional=True),'Existing Agent or state. Inspect before updating.')
    else:
        require((APP/'agent.py').is_file() and UNIT.is_file(),'Existing installation required')
        require(not any((APP/x).is_symlink() for x in FILES),'Symlink in installation')
    for n in FILES:
        f=SRC/n
        require(f.is_file() and not f.is_symlink(),n)
        if n.endswith('.py'): compile(f.read_bytes(),n,'exec')
    require((SRC/SERVICE).is_file(),'Missing service')
    if fresh:
        data=wizard()
        subprocess.run(['apt-get','update'],check=True)
        subprocess.run(['apt-get','install','-y','python3-psutil','python3-paho-mqtt','ca-certificates'],check=True)
    else:
        check()
        BACK.mkdir(mode=0o700,parents=True,exist_ok=True)
        saved=Path(tempfile.mkdtemp(prefix=time.strftime('%Y%m%d-%H%M%S-'),dir=BACK))
        for n in FILES:
            if (APP/n).is_file(): shutil.copy2(APP/n,saved/n)
        shutil.copy2(UNIT,saved/SERVICE)
        if ctl('is-active','--quiet',SERVICE,optional=True): (saved/'running').touch()
        (saved/'ready').touch()
        print('Backup',saved,flush=True)
    require(SRC != APP, "Extract the package outside /opt/mmdvm-agent")
    if fresh: APP.mkdir(mode=0o700)
    try:
        if fresh:
            for n,d in data.items():
                (APP/n).write_text(json.dumps(d,indent=2)+'\n')
        else:
            ctl('stop',SERVICE)
        migrate()
        for n in FILES: atomic(SRC/n,APP/n)
        atomic(SRC/SERVICE,UNIT)
        subprocess.run([sys.executable,'-B',str(APP/'setup_agent.py'),'check'],check=True)
        if fresh or (saved/'running').exists(): start()
        else: ctl('daemon-reload')
        if fresh: ctl('enable',SERVICE)
    except BaseException:
        if fresh:
            if UNIT.exists():
                ctl('disable','--now',SERVICE,optional=True)
                UNIT.unlink()
                ctl('daemon-reload')
            print('Installation interrupted. Inspect',APP,STATE)
        else:
            restore(saved)
            print('Rollback OK')
        raise
    print('OK',action,(SRC/'VERSION').read_text().strip())

def main():
    os.umask(0o077)
    action=sys.argv[1]
    if action=='check': return check()
    require(os.geteuid()==0,'root required')
    with open('/run/mmdvm-agent-deploy.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if action=='rollback':
            saved=Path(sys.argv[2]).resolve()
            require(saved.parent==BACK and saved.stat().st_uid==0,'Invalid backup')
            restore(saved)
            return
        require(action in ('install','update'),'install | update | check | rollback PATH')
        deploy(action)

if __name__=='__main__':
    try: main()
    except (ValueError,KeyError,OSError,subprocess.SubprocessError,configparser.Error,ImportError) as e:
        print('ERROR',type(e).__name__,str(e) if type(e) in (ValueError,KeyError,ModuleNotFoundError) else 'Check files, dependencies and systemd',file=sys.stderr)
        sys.exit(1)
