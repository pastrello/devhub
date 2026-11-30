"""Unit tests for trusted containment smoke probe and reviewed positive fixture.

No model-authored Python is executed in the CI host. Real namespace execution
is an explicit non-root IA-01 laboratory operation.
"""
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import devhub
import sandbox_probe as probe
import sandbox_probe_child as probe_child
import task_manager as tasks
import task_sandbox as sandbox

MODEL = 'qwen2.5-coder:3b'
REFERENCE = Path(__file__).parent / 'fixtures' / 'task001-reference.json'
ORIGINAL = Path(__file__).parent / 'fixtures' / 'task001-original.json'

class SandboxValidationTests(unittest.TestCase):

    def test_exact_pinned_environment_passes(self):
        ok, diagnostics = probe_child.check_environment(probe_child.EXPECTED_ENV)
        self.assertTrue(ok)
        self.assertEqual(diagnostics, {
            'unexpected_names': [],
            'missing_names': [],
            'wrong_value_names': [],
        })

    def test_pwd_absent_or_wrong_fails_without_exposing_value(self):
        for environment in (
            {k: v for k, v in probe_child.EXPECTED_ENV.items() if k != 'PWD'},
            {**probe_child.EXPECTED_ENV, 'PWD': '/tmp/other'},
            {**probe_child.EXPECTED_ENV, 'PWD': '/work/../host'},
        ):
            with self.subTest(environment=sorted(environment)):
                ok, diagnostics = probe_child.check_environment(environment)
                self.assertFalse(ok)
                self.assertIn('PWD',
                              diagnostics['missing_names'] +
                              diagnostics['wrong_value_names'])
                self.assertNotIn('/tmp/other', json.dumps(diagnostics))

    def test_other_environment_values_and_unexpected_keys_fail(self):
        for environment in (
            {**probe_child.EXPECTED_ENV, 'HOME': '/home/devhub'},
            {**probe_child.EXPECTED_ENV, 'LANG': 'C'},
            {**probe_child.EXPECTED_ENV, 'TOKEN': 'not-a-secret'},
        ):
            ok, diagnostics = probe_child.check_environment(environment)
            self.assertFalse(ok)
            self.assertTrue(any(diagnostics.values()))
            self.assertNotIn('not-a-secret', json.dumps(diagnostics))

    def test_bwrap_explicit_pwd_and_cleared_parent_environment(self):
        args = sandbox.command('/usr/bin/bwrap', '/usr/bin/python3.12',
                               Path('/tmp/work'))
        self.assertIn('--clearenv', args)
        self.assertEqual(args.count('--clearenv'), 1)
        env_pairs = [(args[i+1], args[i+2]) for i, x in enumerate(args[:-2])
                     if x == '--setenv']
        self.assertEqual(dict(env_pairs)['PWD'], '/work')
        self.assertEqual(dict(env_pairs)['HOME'], '/nonexistent')
        self.assertEqual(dict(env_pairs)['LANG'], 'C.UTF-8')

    def test_trusted_probe_child_compiles_before_launch(self):
        # In earlier code a literal backslash-n slipped outside a Python
        # string. The mock-launch CI tests missed the resulting SyntaxError.
        # Parse the exact script that the real Bubblewrap will execute.
        child = Path(probe.__file__).with_name('sandbox_probe_child.py')
        source = child.read_text(encoding='utf-8')
        self.assertIn('environment_diagnostics', source)
        compile(source, str(child), 'exec')

    def test_reviewed_reference_fixture_passes_structural_screening_only(self):
        response, model = tasks.read_response_file(str(REFERENCE.resolve()))
        self.assertEqual(model, MODEL)
        outcome = tasks.static_screen(response)
        self.assertEqual(outcome['static_status'], 'passed_pending_review')
        self.assertFalse(outcome['tests_executed'])
        self.assertIsNotNone(outcome['code_sha256'])

    def test_bad_original_fixture_still_fails(self):
        response, _ = tasks.read_response_file(str(ORIGINAL.resolve()))
        self.assertEqual(tasks.static_screen(response)['static_status'], 'failed')

    def test_reference_import_stays_unverified_and_requires_review(self):
        with tempfile.TemporaryDirectory() as root:
            state = devhub.State(Path(root))
            tasks.create(state, 'task-ref-001', model=MODEL)
            result = tasks.evaluate_file(state, 'task-ref-001', str(REFERENCE.resolve()))
            self.assertEqual(result['task']['acceptance_status'],
                             'static_passed_review_required')
            self.assertTrue(result['task']['human_review_required'])
            self.assertEqual(result['task']['provider_status'], 'not_checked')
            self.assertFalse(result['task']['generated_code_executed'])
            self.assertEqual(tasks.load(state, 'task-ref-001')['result']['source'],
                             'operator_imported_unverified')
            state.db.close()

    def test_probe_reuses_identical_namespace_and_mount_policy(self):
        args = probe._command('/usr/bin/bwrap', '/usr/bin/python3.12',
                              Path('/tmp/work'), Path('/tmp/private'), 10001,
                              12345, 318)
        expected = sandbox.command('/usr/bin/bwrap', '/usr/bin/python3.12',
                                   Path('/tmp/work'))
        self.assertEqual(args[:-5], expected[:-1])
        self.assertEqual(args[-5], '/work/probe.py')
        self.assertEqual(args[-4:], ['/tmp/private','10001','12345','318'])
        self.assertIn('--unshare-net', args)
        self.assertIn('--unshare-pid', args)
        self.assertIn('--unshare-user', args)
        self.assertNotIn('--bind', args)

    def test_probe_refuses_without_explicit_confirmation(self):
        with patch('sandbox_probe.sandbox.preflight') as preflight, \
             patch('sandbox_probe.subprocess.Popen') as launch:
            with self.assertRaisesRegex(sandbox.SandboxError,
                                        '--confirm-isolation-probe'):
                probe.check()
            preflight.assert_not_called()
            launch.assert_not_called()

    def test_probe_refuses_if_sandbox_unavailable(self):
        with patch('sandbox_probe.sandbox.preflight',
                   side_effect=sandbox.SandboxError('requires non-root')), \
             patch('sandbox_probe.subprocess.Popen') as launch:
            with self.assertRaisesRegex(sandbox.SandboxError, 'non-root'):
                probe.check(confirmed=True)
            launch.assert_not_called()

    def _mock_launch(self, fake_report):
        """Return an API-level fake that never spawns a process."""
        def fake_popen(args, **kwargs):
            self.assertIn('--unshare-net', args)
            self.assertIn('--unshare-user', args)
            self.assertNotIn('--bind', args)
            self.assertEqual(kwargs['cwd'], '/')
            self.assertFalse(kwargs.get('shell', False))
            kwargs['stdout'].write(json.dumps(fake_report).encode())
            kwargs['stdout'].flush()
            child = MagicMock()
            child.wait.return_value = 0
            return child
        return fake_popen

    def _run_mocked(self, report):
        fake_preflight = ('/usr/bin/bwrap','/usr/bin/python3.12',
                          Path('/usr/local/probe-oracle.py'))
        with patch('sandbox_probe.sandbox.preflight',
                   return_value=fake_preflight), \
             patch('sandbox_probe.subprocess.Popen',
                   side_effect=self._mock_launch(report)) as launch:
            outcome = probe.check(confirmed=True)
            self.assertEqual(launch.call_count, 1)
        return outcome

    def test_probe_success_is_only_a_smoke_test(self):
        flags = {key: True for key in probe.CHECKS}
        result = self._run_mocked({'schema': 1, 'checks': flags})
        self.assertEqual(result['status'], 'passed')
        self.assertEqual(result['scope'],
                         'non_destructive_namespace_smoke_test')
        self.assertEqual(result['checks_passed'], len(probe.CHECKS))
        self.assertFalse(result['generated_code_executed'])
        self.assertIn('do not prove', result['warning'])

    def test_probe_detects_failure_not_false_success(self):
        flags = {key: True for key in probe.CHECKS}
        flags['host_loopback_isolated'] = False
        result = self._run_mocked({'schema': 1, 'checks': flags})
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['checks_passed'], len(probe.CHECKS)-1)
        self.assertFalse(result['checks']['host_loopback_isolated'])

    def test_probe_rejects_invalid_report_schema(self):
        fake_preflight = ('/usr/bin/bwrap','/usr/bin/python3.12',
                          Path('/usr/local/probe-oracle.py'))
        with patch('sandbox_probe.sandbox.preflight',
                   return_value=fake_preflight), \
             patch('sandbox_probe.subprocess.Popen',
                   side_effect=self._mock_launch(
                       {'schema': 1, 'checks': {'unverified': True}})):
            with self.assertRaisesRegex(sandbox.SandboxError, 'invalid schema'):
                probe.check(confirmed=True)

    def test_extra_environment_key_is_reported_without_value_or_approval(self):
        checks = {key: True for key in probe.CHECKS}
        checks['clean_environment'] = False
        result = self._run_mocked({'schema': 1, 'checks': checks,
                                   'environment_diagnostics': {
                                       'unexpected_names': ['LC_CTYPE'],
                                       'missing_names': []}})
        self.assertEqual(result['status'], 'failed')
        self.assertEqual(result['checks_passed'], len(probe.CHECKS)-1)
        self.assertEqual(result['environment_diagnostics']['unexpected_names'],
                         ['LC_CTYPE'])
        self.assertNotIn('C.UTF-8', json.dumps(result))

    def test_untrusted_environment_key_diagnostic_rejected(self):
        checks = {key: True for key in probe.CHECKS}
        checks['clean_environment'] = False
        preflight = ('/usr/bin/bwrap', '/usr/bin/python3.12',
                     Path('/usr/local/probe-oracle.py'))
        with patch('sandbox_probe.sandbox.preflight',
                   return_value=preflight), \
             patch('sandbox_probe.subprocess.Popen',
                   side_effect=self._mock_launch({
                       'schema': 1, 'checks': checks,
                       'environment_diagnostics': {
                           'unexpected_names': ['SECRET=value'], 'missing_names': []}})):
            with self.assertRaisesRegex(sandbox.SandboxError,
                                        'environment diagnostic invalid'):
                probe.check(confirmed=True)

    def test_unequal_diagnostic_and_success_is_rejected(self):
        checks = {key: True for key in probe.CHECKS}
        preflight = ('/usr/bin/bwrap', '/usr/bin/python3.12',
                     Path('/usr/local/probe-oracle.py'))
        with patch('sandbox_probe.sandbox.preflight',
                   return_value=preflight), \
             patch('sandbox_probe.subprocess.Popen',
                   side_effect=self._mock_launch({
                       'schema': 1, 'checks': checks,
                       'environment_diagnostics': {
                           'unexpected_names': ['LC_CTYPE'], 'missing_names': []}})):
            with self.assertRaisesRegex(sandbox.SandboxError,
                                        'Contradictory environment'):
                probe.check(confirmed=True)

    def test_cli_sandbox_check_is_opt_in(self):
        with tempfile.TemporaryDirectory() as root, \
             patch('sys.stdout',io.StringIO()), \
             patch('sys.stderr',new_callable=io.StringIO) as stderr, \
             patch('sandbox_probe.sandbox.preflight') as preflight:
            exitcode = devhub.main(['--state',root,'tasks','sandbox-check'])
            self.assertEqual(exitcode, 2)
            self.assertIn('--confirm-isolation-probe', stderr.getvalue())
            preflight.assert_not_called()

    def test_cli_sandbox_check_can_report_trusted_probe(self):
        with tempfile.TemporaryDirectory() as root, \
             patch('sys.stdout',io.StringIO()), \
             patch('sandbox_probe.check', return_value={
                    'status': 'passed','checks_passed':13,
                    'generated_code_executed': False}) as check:
            exitcode = devhub.main(['--state',root,'tasks','sandbox-check',
                                    '--confirm-isolation-probe'])
            self.assertEqual(exitcode, 0)
            check.assert_called_once_with(confirmed=True)

    def test_cli_failed_containment_check_has_nonzero_exit(self):
        with tempfile.TemporaryDirectory() as root, \
             patch('sys.stdout',io.StringIO()), \
             patch('sandbox_probe.check', return_value={
                    'status': 'failed','checks_passed':12,
                    'generated_code_executed': False}) as check:
            exitcode = devhub.main(['--state',root,'tasks','sandbox-check',
                                    '--confirm-isolation-probe'])
            self.assertEqual(exitcode, 2)
            check.assert_called_once_with(confirmed=True)

if __name__ == '__main__':
    unittest.main()
