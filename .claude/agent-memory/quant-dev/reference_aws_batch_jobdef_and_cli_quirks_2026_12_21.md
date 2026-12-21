---
name: reference-aws-batch-jobdef-and-cli-quirks
description: AWS Batch normalises a registered jobdef (env order, action case, default keys); aws CLI reads file:///dev/stdin; fleet secret/IAM facts; how to test deploy tools on a laptop that holds live creds
metadata:
  type: reference
---

- **Batch normalises what you register.** describe-job-definitions returns `environment` reordered, lowercases `evaluateOnExit` `action` (RETRY → retry), and adds `volumes`/`mountPoints`/`ulimits` = [], `logConfiguration.secretOptions` = [], `fargatePlatformConfiguration.platformVersion` = LATEST, and `parameters`/`tags` = {}. So compare env as a name→value map and ignore those defaults. `secrets` order IS preserved, so compare secrets by name→binding.
- **aws CLI reads `file:///dev/stdin` for any parameter** (verified on 2.34.45, read-only, with describe-secret). Use it to create or put a secret with the value piped in: never argv, a temp file or the terminal. `rm` is denied here, so a temp file could not be cleaned up anyway.
- The CLI user has NO secretsmanager:GetSecretValue (by design). Fleet secrets use the default KMS key (`KmsKeyId` null), and the exec role has no kms:Decrypt, so a new secret must not pass `--kms-key-id`.
- The exec role `archondex-paper-exec-role` has ONE inline policy, `read-alpaca-paper-secret`, plus the AmazonECSTaskExecutionRolePolicy managed policy. Accounts 2 and 3 bind NO ANTHROPIC key, only account 1 does, and the provisioner agrees.
- **Testing deploy tools here:** this laptop holds live `archondex` creds, so a fake that fails to patch would REALLY register or PUT. Pattern that worked: an autouse fixture replaces `subprocess.run` with a function that raises, and each test installs a FakeAWS at the `subprocess.run` level that dispatches on `(service, op)`. That exercises the real `aws()` parsing in all three tools. Then a mutate-run-restore harness in a git-archive copy (27/27 bit for T-452).
- `grep` naming `scripts/archive_altdata_t136.py` in Bash is refused by the privacy plugin (it holds the SEC contact). Use Read. See [[feedback-privacy-files-and-transport-locks]].
