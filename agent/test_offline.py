"""Run locally with python3 -B test_offline.py. No host service or broker calls."""
import json, tempfile, sqlite3, unittest
from unittest.mock import patch
from pathlib import Path
import setup_agent as s
import system_commands, system_executor, mobile_commands, mobile_agent_guard, agent

class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        for k in ('APP','BACK','STATE','UNIT'):
            p=patch.object(s,k,root/k)
            p.start()
            self.addCleanup(p.stop)
        self.ini=root/'radio.ini'
        self.ini.write_text('[General]\nCallsign=N0CALL\n[MQTT]\nName=mmdvm/TEST\nPassword=PRIVATE_SENTINEL\n[Remote Control]\nEnable=1\n')
        self.config=dict(node_id='TEST',topic_prefix='mmdvm/TEST/agent/v1',interval_seconds=10,
            mmdvm_ini=str(self.ini),broker_settings_file=str(s.APP/'broker.json'),control_enabled=False)
        self.b=dict(host='localhost',port=1883,tls=False)
    def test_radio(self):
        mobile_commands.validate('cw TEST')
        for x in ('cw ', 'cw a','cw '+'A'*61,'shell'):
            with self.assertRaises(ValueError): mobile_commands.validate(x)
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(agent.radio_config(self.config)))
    def test_service(self):
        for x in ('network.config','service.restart ssh','service.stop unknown','exec'):
            with self.assertRaises(ValueError): system_commands.validate(x)
        self.assertFalse(system_executor.SystemExecutor().execute('system.reboot')['success'])
    def test_options(self):
        s.validate(self.config,lambda k:self.b)
        self.config.update(system_control_enabled=True,reboot_enabled=True)
        with self.assertRaises(ValueError): s.validate(self.config,lambda k:self.b)
        s.validate(self.config,lambda k:dict(self.b,tls=True,username='test',password='test'))
        self.config.update(system_control_enabled=False,control_enabled=True,mmdvm_topic_base='mmdvm/TEST')
        s.validate(self.config,lambda k:self.b)
        self.config.update(mmdvm_topic_base='wrong')
        with self.assertRaises(ValueError): s.validate(self.config,lambda k:self.b)
    def test_migration(self):
        s.APP.mkdir()
        g=mobile_agent_guard.CommandGuard(s.APP/'system-control.sqlite3')
        r=dict(operation_id='mock',created_at=s.time.time())
        g.check(r)
        s.migrate()
        with self.assertRaises(ValueError): mobile_agent_guard.CommandGuard(s.STATE/'system-control.sqlite3').check(r)
    def test_deploy(self):
        def fake_ctl(action,*args,**kwargs): return action!='cat'
        with patch.object(s,'ctl',fake_ctl),patch.object(s.time,'sleep'),patch.object(s,'wizard',return_value={'agent.json':self.config,'broker.json':self.b}),patch.object(s.subprocess,'run'):
            s.deploy('install')
            s.check()
            with self.assertRaises(ValueError): s.deploy('install')
            private=(s.APP/'agent.json').read_bytes()
            (s.APP/'VERSION').write_text('old')
            with patch.object(s,'start',side_effect=[RuntimeError('test'),None]):
                with self.assertRaises(RuntimeError): s.deploy('update')
            self.assertEqual((s.APP/'VERSION').read_text(),'old')
            s.deploy('update')
            self.assertEqual((s.APP/'VERSION').read_text().strip(),agent.VERSION)
            self.assertEqual((s.APP/'agent.json').read_bytes(),private)
            self.assertFalse(list(s.BACK.rglob('*.json')))

if __name__=='__main__': unittest.main()
