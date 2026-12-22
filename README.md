# sigstore-test

Test: sign a file in GitHub Actions with sigstore, without keeping any
key, and verify it in a second job that has no secret at all.

Background: in `feedstock-ci-fingerprint` a re-render service signs a
file with a long-lived key. Sigstore could replace that key.

## What the workflow does

`.github/workflows/sigstore.yml`, started by hand, has two jobs.

**sign** (stands in for the re-render service)

1. Writes a small file, `statement.json`.
2. Runs `sigstore sign`. Behind that one command:
   - the job asks GitHub for its identity token ("I am this workflow in
     this repository");
   - it makes a new key pair;
   - sigstore's certificate office checks GitHub's token and returns a
     certificate for the key, valid for about 10 minutes;
   - the file is signed, the signature is written to sigstore's public
     log, and the key is thrown away.
3. The result is `statement.sigstore.json`, the bundle: signature,
   certificate and log receipt.
4. `show.py` prints what is in the bundle: who signed, the validity of
   the certificate, and the log entry.

**verify** (stands in for the upload server)

It gets only the two files. It has no token permission and no secret.

1. Verify, expecting this repository's workflow: must pass.
2. Verify, expecting another repository's workflow: must fail.
3. Change the statement and verify: must fail.

## Running it

Every run writes a permanent, public entry into sigstore's log. The
entry names this repository, the workflow and the commit, even if the
repository is private. That is why the workflow only starts by hand:

```
gh workflow run sigstore.yml
```

## Locally

Verification needs no login, so a downloaded bundle can also be checked
on a laptop:

```
pixi run sigstore verify identity statement.json \
  --bundle statement.sigstore.json \
  --cert-identity https://github.com/OWNER/sigstore-test/.github/workflows/sigstore.yml@refs/heads/main \
  --cert-oidc-issuer https://token.actions.githubusercontent.com
```
