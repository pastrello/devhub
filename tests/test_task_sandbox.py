"""Fail-closed sandbox unit tests; do NOT run generated code on CI host."""
import io
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import devhub
import task_manager as tm
import task_sandbox as sb
import task_sandbox_oracle as oracle

MODEL='qwen2.5-coder:3b'
GOOD='''import re
import unittest
WORKER_ID=re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
def validate_worker_id(worker_id):
    return isinstance(worker_id,str) and WORKER_ID.fullmatch(worker_id) is not None
class TestWorkerId(unittest.TestCase):
    def test_a(self): pass
    def test_b(self): pass
    def test_c(self): pass
'''
BAD='''import re
import unittest
WORKER_ID=re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
def validate_worker_id(worker_id):
    return WORKER_ID.fullmatch(worker_id) is not None or worker_id == "ABC"
class TestWorkerId(unittest.TestCase):
    def test_a(self): pass
    def test_b(self): pass
    def test_c(self): pass
'''

class SandboxTests(unittest.TestCase):
    def test_independent_oracle_has_adversarial_coverage(self):
        values=oracle.cases()
        self.assertGreaterEqual(len(values),sb.MIN_CASES)
        self.assertIn('ia-01', values)
        self.assertIn('jane.doe-456', values)
        self.assertIn('a'*64, values)
        self.assertTrue(oracle.PATTERN.fullmatch('ia-01'))
        self.assertFalse(oracle.PATTERN.fullmatch('jane.doe-456'))

    def test_rejects_root_even_with_bwrap_installed(self):
        with patch('task_sandbox.os.geteuid',return_value=0), \
             patch('task_sandbox.shutil.which',return_value='/usr/bin/bwrap'):
            with self.assertRaisesRegex(sb.SandboxError,'root'):
                sb.preflight()

    def test_missing_bwrap_rejected_without_host_execution(self):
        with patch('task_sandbox.os.geteuid',return_value=1001), \
             patch('task_sandbox.shutil.which',return_value=None), \
             patch('task_sandbox.subprocess.Popen') as launch:
            with self.assertRaisesRegex(sb.SandboxError,'bubblewrap'):
                sb.verify(GOOD)
            launch.assert_not_called()

    def test_fake_bwrap_in_path_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'bwrap';p.write_text('untrusted wrapper')
            p.chmod(0o755)
            with patch('task_sandbox.os.geteuid',return_value=1001), \
                 patch('task_sandbox.shutil.which',return_value=str(p)):
                with self.assertRaisesRegex(sb.SandboxError,'trusted /usr/bin/bwrap'):
                    sb.preflight()

    def test_bwrap_command_includes_isolation_controls(self):
        argv=sb.command('/usr/bin/bwrap','/usr/bin/python3.12',Path('/tmp/work'))
        for option in ('--unshare-user','--unshare-net','--unshare-pid',
                       '--unshare-ipc','--unshare-uts','--cap-drop',
                       '--clearenv','--ro-bind','--die-with-parent'):
            self.assertIn(option,argv)
        self.assertIn('ALL',argv)
        self.assertEqual(argv[-4:],['-I','-S','-B','/work/oracle.py'])

    def test_sandbox_never_mounts_host_sensitive_directories(self):
        argv=sb.command('/usr/bin/bwrap','/usr/bin/python3.12',Path('/tmp/work'))
        for forbidden in ('/etc','/root','/home','/var/lib','/var/lib/ollama',
                          '/software/devhub','/dev/nvidia0'):
            self.assertNotIn(forbidden,argv)

    def test_functional_verify_requires_confirmation(self):
        with tempfile.TemporaryDirectory() as d:
            state=devhub.State(Path(d))
            tm.create(state,'task-001',model=MODEL)
            tm.evaluate(state,'task-001',GOOD,source='fixture')
            with patch('task_sandbox.verify') as runner:
                with self.assertRaisesRegex(tm.TaskError,'--confirm-untrusted-execution'):
                    tm.verify(state,'task-001')
                runner.assert_not_called()
            state.db.close()

    def test_statically_plausible_but_wrong_code_is_never_auto_approved(self):
        self.assertEqual(tm.static_screen(BAD)['static_status'],'passed_pending_review')
        with tempfile.TemporaryDirectory() as d:
            state=devhub.State(Path(d))
            tm.create(state,'task-001',model=MODEL)
            tm.evaluate(state,'task-001',BAD,source='fixture')
            report={'status':'failed','reason':'independent_cases',
                    'total_cases':141,'failed_cases':70,'examples':[],
                    'executed_in_sandbox':True,'tests_executed':True,
                    'human_review_required':True}
            with patch('task_sandbox.verify',return_value=report) as runner:
                result=tm.verify(state,'task-001',confirm_untrusted_execution=True)
                runner.assert_called_once()
            self.assertEqual(result['task']['functional_status'],'failed')
            self.assertEqual(result['task']['acceptance_status'],'acceptance_failed')
            self.assertTrue(result['task']['generated_code_executed'])
            state.db.close()

    def test_passed_oracle_requires_human_review(self):
        with tempfile.TemporaryDirectory() as d:
            state=devhub.State(Path(d))
            tm.create(state,'task-001',model=MODEL)
            tm.evaluate(state,'task-001',GOOD,source='fixture')
            report={'status':'passed','reason':'independent_cases',
                    'total_cases':141,'failed_cases':0,'examples':[],
                    'executed_in_sandbox':True,'tests_executed':True,
                    'human_review_required':True}
            with patch('task_sandbox.verify',return_value=report):
                result=tm.verify(state,'task-001',confirm_untrusted_execution=True)
            self.assertEqual(result['task']['acceptance_status'],
                             'functional_passed_review_required')
            self.assertTrue(result['task']['human_review_required'])
            self.assertEqual(tm.load(state,'task-001')['history'][-1]
                             ['functional_assessment']['tests_executed'],True)
            state.db.close()

    def test_sandbox_unavailable_does_not_mutate_task(self):
        with tempfile.TemporaryDirectory() as d:
            state=devhub.State(Path(d))
            tm.create(state,'task-001',model=MODEL)
            tm.evaluate(state,'task-001',GOOD,source='fixture')
            before=tm.load(state,'task-001')['updated_at']
            with patch('task_sandbox.verify',side_effect=sb.SandboxError('bubblewrap missing')):
                with self.assertRaisesRegex(tm.TaskError,'no unsandboxed fallback'):
                    tm.verify(state,'task-001',confirm_untrusted_execution=True)
            record=tm.load(state,'task-001')
            self.assertEqual(record['functional_status'],'not_run')
            self.assertEqual(record['updated_at'],before)
            self.assertFalse(record['generated_code_executed'])
            state.db.close()

    def test_inconclusive_oracle_not_misreported_as_executed(self):
        with tempfile.TemporaryDirectory() as d:
            state=devhub.State(Path(d))
            tm.create(state,'task-001',model=MODEL)
            tm.evaluate(state,'task-001',GOOD,source='fixture')
            report={'status':'failed','reason':'candidate_or_sandbox_exit',
                    'executed_in_sandbox':False,'tests_executed':False}
            with patch('task_sandbox.verify',return_value=report):
                out=tm.verify(state,'task-001',confirm_untrusted_execution=True)
            self.assertFalse(out['task']['generated_code_executed'])
            self.assertEqual(out['task']['functional_status'],'inconclusive')
            self.assertEqual(out['task']['acceptance_status'],
                             'static_passed_review_required')
            state.db.close()

    def test_runner_consumes_only_bounded_structured_oracle_output(self):
        from unittest.mock import MagicMock
        valid={'schema':1,'total_cases':141,'failed_cases':0,'examples':[],
               'all_passed':True}
        def fake_popen(args, **kwargs):
            self.assertIn('--unshare-net',args)
            self.assertIn('--unshare-user',args)
            self.assertNotIn('--bind',args)
            kwargs['stdout'].write(json.dumps(valid).encode('utf-8'))
            kwargs['stdout'].flush()
            instance=MagicMock()
            instance.wait.return_value=0
            return instance
        oracle_path=Path(sb.__file__).with_name('task_sandbox_oracle.py')
        with patch('task_sandbox.preflight',
                   return_value=('/usr/bin/bwrap','/usr/bin/python3.12',oracle_path)), \
             patch('task_sandbox.subprocess.Popen',side_effect=fake_popen):
            report=sb.verify(GOOD)
        self.assertEqual(report['status'],'passed')
        self.assertEqual(report['total_cases'],141)
        self.assertTrue(report['tests_executed'])

    def test_runner_rejects_invalid_oracle_report(self):
        from unittest.mock import MagicMock
        def fake_popen(args, **kwargs):
            kwargs['stdout'].write(b'{"schema":1,"all_passed":true}')
            kwargs['stdout'].flush()
            instance=MagicMock()
            instance.wait.return_value=0
            return instance
        oracle_path=Path(sb.__file__).with_name('task_sandbox_oracle.py')
        with patch('task_sandbox.preflight',
                   return_value=('/usr/bin/bwrap','/usr/bin/python3.12',oracle_path)), \
             patch('task_sandbox.subprocess.Popen',side_effect=fake_popen):
            report=sb.verify(GOOD)
        self.assertEqual(report['status'],'failed')
        self.assertEqual(report['reason'],'invalid_oracle_report')
        self.assertFalse(report['tests_executed'])

    def test_experimental_installers_refuse_deployment(self):
        import subprocess
        root = Path(__file__).resolve().parent.parent
        for script, args in (('install-system.sh',['--install']), ('install.sh',[])):
            result = subprocess.run(['bash',script,*args], cwd=root,
                                    capture_output=True,text=True,timeout=5)
            self.assertEqual(result.returncode,2)
            self.assertIn('installation disabled',result.stderr)

    def test_cli_verification_blocked_by_default(self):
        with tempfile.TemporaryDirectory() as d:
            with patch('sys.stdout',io.StringIO()),patch('sys.stderr',io.StringIO()):
                self.assertEqual(devhub.main(['--state',d,'tasks','create',
                     '--id','task-001','--model',MODEL]),0)
                with patch('task_sandbox.verify') as runner:
                    self.assertEqual(devhub.main(['--state',d,'tasks','verify','task-001']),2)
                    runner.assert_not_called()

if __name__=='__main__':
    unittest.main()
