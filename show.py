"""Print what is inside a sigstore bundle: who signed, when, and where it is logged."""

import base64
import json
import sys
from datetime import datetime, timezone

from cryptography import x509

# The fields sigstore's certificate office copies from GitHub's identity token.
FIELDS = {
    "8": "issuer",
    "12": "repository",
    "14": "ref",
    "13": "commit",
    "20": "trigger",
    "11": "runner",
    "21": "run",
    "22": "visibility",
}
PREFIX = "1.3.6.1.4.1.57264.1."


def text(der: bytes) -> str:
    """The string inside a DER-encoded UTF8String."""
    skip = 2 if der[1] < 0x80 else 2 + (der[1] & 0x7F)
    return der[skip:].decode()


bundle = json.load(open(sys.argv[1]))
material = bundle["verificationMaterial"]
cert = x509.load_der_x509_certificate(
    base64.b64decode(material["certificate"]["rawBytes"])
)

names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
print("signed by: ", names[0].value)
print("valid from:", cert.not_valid_before_utc)
print("valid to:  ", cert.not_valid_after_utc)

values = {
    ext.oid.dotted_string.removeprefix(PREFIX): ext.value.value
    for ext in cert.extensions
    if ext.oid.dotted_string.startswith(PREFIX)
}
for number, name in FIELDS.items():
    if number in values:
        print(f"  {name + ':':<12}{text(values[number])}")

for entry in material["tlogEntries"]:
    when = datetime.fromtimestamp(int(entry["integratedTime"]), timezone.utc)
    print("log entry: ", entry["logIndex"], "at", when)
