# sigstore-test

Test: sign a file in GitHub Actions with sigstore, without keeping any
key, and verify it in a second job that has no secret at all.

## The actual problem

1. Every conda-forge feedstock has CI files. They tell GitHub how to
   build the package and upload it.
2. A program (conda-smithy) writes these files. Nobody reads them.
3. So someone could change one by hand, and nobody would notice. The
   package would be built with the changed file and published.

**The plan against that** (prototype:
[feedstock-ci-fingerprint](https://github.com/DerThorsten/feedstock-ci-fingerprint))

4. Only one trusted service writes the CI files.
5. It also writes a small file into the feedstock: "the CI files have
   these hashes", and signs it.
6. Before publishing a package, the upload server checks that signature
   and compares the hashes with the CI files that were built.

**The weak spot of that plan**

7. To sign, the service needs a secret key, and it needs it for years.
8. It is one key for all feedstocks. Whoever steals it can approve any
   CI file in any feedstock.
9. The service has to run untrusted recipes right next to that key.

This repository tests whether sigstore can remove the key.

## The flow with sigstore, step by step

**Re-render (the service)**

1. A maintainer asks for a re-render.
2. The service runs as a GitHub Actions job. It writes the CI files and
   the file with their hashes.
3. It asks GitHub: "who am I?" GitHub answers with a signed note: "you
   are the re-render workflow in conda-forge's repository".
4. The job makes a brand new key, shows GitHub's note to sigstore, and
   gets a certificate: "this key belongs to the re-render workflow,
   valid for 10 minutes".
5. It signs the file with the hashes, sigstore writes the signature
   into its public logbook, and the job throws the key away.
6. The service commits the CI files, the file with the hashes, and the
   **bundle** (signature, certificate, logbook receipt) to the
   feedstock.

**Build and upload (the feedstock's CI)**

7. The maintainer merges. CI builds the package.
8. The job sends the upload request, together with GitHub's signed note
   saying which commit it runs for.

**Check (the upload server)**

9. The server reads the commit from GitHub's note and looks at that
   commit.
10. It checks the bundle: is the certificate from sigstore, does it
    name conda-forge's re-render workflow, does the signature fit the
    file with the hashes, was it logged in time?
11. It hashes the CI files of that commit and compares.
12. All good: publish. Anything else: do not publish.

The server needs no secret for any of this. The only thing it has to
know in advance is the name of the workflow it trusts.

```mermaid
sequenceDiagram
    participant M as Maintainer
    participant S as Re-render service<br>(GitHub Actions job)
    participant X as sigstore
    participant F as Feedstock repo
    participant C as CI job
    participant U as Upload server

    M->>S: please re-render
    S->>S: write CI files + file with their hashes
    S->>X: GitHub's note "I am the re-render workflow" + new key
    X->>S: certificate, valid 10 minutes
    S->>S: sign the hashes file, throw the key away
    S->>X: record the signature in the public logbook
    S->>F: commit CI files + hashes file + bundle
    M->>F: merge
    F->>C: build starts
    C->>U: upload request + GitHub's note "I run commit X"
    U->>F: read commit X
    U->>U: check bundle, compare hashes
    alt all good
        U->>U: publish package
    else
        U->>M: refuse
    end
```

**What this repository tests of that:** steps 3 to 5 and step 10, with
a made-up file in place of the hashes file. The rest is in
`feedstock-ci-fingerprint`.

## What sigstore does, in simple steps

**The worry**

1. To sign something you normally need a secret key.
2. The key has to be stored somewhere for a long time.
3. Whoever steals it can sign anything in your name, until someone
   notices.

**Step 1: no key, but an identity**

4. Sigstore is a free public service. It has a certificate office and a
   public logbook.
5. Our signer is a GitHub Actions job. GitHub can give it a signed note:
   "this job is workflow W in repository R".
6. The job makes a brand new key pair, only for this one signature.
7. It shows GitHub's note to the certificate office. The office answers
   with a certificate: "this key belongs to workflow W in repository R,
   valid for 10 minutes".

**Step 2: sign and log**

8. The job signs the file with the new key.
9. The signature is written into the public logbook, with the time.
   Entries can never be changed or removed.
10. The job throws the key away. There is nothing left to steal.
11. What remains is the file and a **bundle** next to it: the signature,
    the certificate and the logbook receipt.

**Step 3: the check**

12. Someone else gets the file and the bundle. They need no secret.
13. Is the certificate really from sigstore's certificate office?
14. Does it name the workflow and repository we expect?
15. Does the signature fit the file?
16. Does the logbook receipt show that it was signed while the
    certificate was valid?
17. All yes: accept. Anything else: refuse.

**In one sentence:** instead of "signed with key K", the check is
"signed by workflow W in repository R at time T", and GitHub and
sigstore vouch for it.

The same as a picture:

```mermaid
sequenceDiagram
    participant J as Signing job
    participant G as GitHub
    participant O as Certificate office
    participant L as Public logbook
    participant V as Verifier

    J->>G: who am I?
    G->>J: signed note: workflow W in repo R
    J->>J: make a new key pair
    J->>O: note + public key
    O->>O: check GitHub's note
    O->>J: certificate, valid 10 minutes
    J->>J: sign the file
    J->>L: record the signature
    L->>J: receipt with timestamp
    J->>J: throw the key away
    J->>V: file + bundle
    V->>V: check certificate, identity, signature, receipt
```

## The bundle

`statement.sigstore.json`, written next to the signed file. It holds:

- **the signature** of the file;
- **the certificate**: the public key, the identity (workflow,
  repository, branch, commit), and its 10 minutes of validity;
- **the logbook receipt**: the entry number and the time of signing.

`show.py` prints these.

## What the verifier checks

```mermaid
flowchart TD
    A[File + bundle] --> B{Certificate issued by<br>sigstore?}
    B -- no --> R[Refuse]
    B -- yes --> C{Names the expected<br>workflow and repository?}
    C -- no --> R
    C -- yes --> D{Signature fits<br>the file?}
    D -- no --> R
    D -- yes --> E{Logged while the<br>certificate was valid?}
    E -- no --> R
    E -- yes --> P[Accept]
```

| Check | What it stops |
|---|---|
| Certificate from sigstore | a self-made certificate |
| Expected workflow and repository | a valid signature made by somebody else's workflow |
| Signature fits the file | a changed file |
| Logbook receipt | using a certificate after its 10 minutes |

## Result

Run on 2026-12-22: all steps behaved as expected. The signed file
verified, and both "must fail" checks failed. The bundle from that run
also verified on a laptop, with no login.

What `show.py` printed for the bundle:

```
signed by:  https://github.com/DerThorsten/sigstore-test/.github/workflows/sigstore.yml@refs/heads/main
valid from: 2026-12-22 12:17:26+00:00
valid to:   2026-12-22 12:27:26+00:00
  issuer:     https://token.actions.githubusercontent.com
  repository: https://github.com/DerThorsten/sigstore-test
  ref:        refs/heads/main
  commit:     7c9bb893ae05a13f0cca5d7d7f5c4d982e90503d
  trigger:    workflow_dispatch
  runner:     github-hosted
  run:        https://github.com/DerThorsten/sigstore-test/actions/runs/51055258217/attempts/1
  visibility: public
log entry:  4546091083 at 2026-12-22 12:17:27+00:00
```

So the certificate carries the same facts as GitHub's identity token:
repository, branch, commit, what started the job, and the run. Signing
took about two seconds.

## Compared to a key of our own

| | Own key | Sigstore |
|---|---|---|
| Who may sign | whoever holds the key file | only that one workflow |
| What can be stolen | the key, usable for years | nothing lasting |
| Changing keys | old signatures become invalid | not needed |
| Record of signatures | none | public logbook |
| Works offline | yes | signing no, verifying yes |

## Caveats

- **Trust moves, it does not vanish.** Whoever can change the signing
  workflow in its repository decides what gets signed. That repository
  is what has to be protected.
- **You rely on GitHub and on sigstore.** GitHub must say truthfully
  which workflow runs. Sigstore's certificate office and logbook must be
  honest, and they must be reachable when signing.
- **The logbook is public and permanent.** Every signature leaves an
  entry naming the repository, the workflow and the commit, also for
  private repositories.
- **A signature says who signed, not that the content is good.** If the
  workflow signs something bad, the signature is still valid.
- **Old signatures stay valid.** Nothing here stops someone from
  presenting an older signed file again.

## What this test is, and is not

| Real system | In this test |
|---|---|
| Re-render service | the job `sign`, which signs a made-up `statement.json` |
| Upload server | the job `verify`, with no token permission and no secret |
| Fingerprint of CI files | not here; see `feedstock-ci-fingerprint` |

## The workflow

`.github/workflows/sigstore.yml`, started by hand:

- **sign**: writes `statement.json`, runs `sigstore sign`, prints the
  bundle with `show.py`, and hands both files to the next job.
- **verify**:
  1. expecting this repository's workflow: must pass;
  2. expecting another repository's workflow: must fail;
  3. after changing the statement: must fail.

It only starts by hand because every run writes a permanent entry into
the public logbook:

```
gh workflow run sigstore.yml
```

## Locally

Verifying needs no login, so a downloaded bundle can also be checked on
a laptop:

```
pixi run sigstore verify identity statement.json \
  --bundle statement.sigstore.json \
  --cert-identity https://github.com/DerThorsten/sigstore-test/.github/workflows/sigstore.yml@refs/heads/main \
  --cert-oidc-issuer https://token.actions.githubusercontent.com
```
