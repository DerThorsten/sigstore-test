"""Print what is inside a sigstore bundle: who signed, when, and where it is logged."""

import base64
import json
import sys
from datetime import datetime, timezone

from cryptography import x509

bundle = json.load(open(sys.argv[1]))
material = bundle["verificationMaterial"]
cert = x509.load_der_x509_certificate(
    base64.b64decode(material["certificate"]["rawBytes"])
)

names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
print("signed by: ", [name.value for name in names])
print("valid from:", cert.not_valid_before_utc)
print("valid to:  ", cert.not_valid_after_utc)

# sigstore's own fields in the certificate (issuer, repository, commit, ...)
for ext in cert.extensions:
    oid = ext.oid.dotted_string
    if oid.startswith("1.3.6.1.4.1.57264.1."):
        text = ext.value.value.decode(errors="replace")
        print(f"  {oid}: {text.lstrip(chr(12)).strip()}")

for entry in material["tlogEntries"]:
    when = datetime.fromtimestamp(int(entry["integratedTime"]), timezone.utc)
    print("log entry: ", entry["logIndex"], "at", when)
