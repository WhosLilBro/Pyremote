# crypto.py

import hashlib
import ssl
import os
import sys


def _data_dir():
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
    d = os.path.join(base, "pyremote_data")
    os.makedirs(d, exist_ok=True)
    return d


def _cert_dir():
    d = os.path.join(_data_dir(), "certs")
    os.makedirs(d, exist_ok=True)
    return d


def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _cert_paths():
    d = _cert_dir()
    return os.path.join(d, "server.crt"), os.path.join(d, "server.key")


def _gen_cert():
    cert_file, key_file = _cert_paths()
    if os.path.exists(cert_file) and os.path.exists(key_file):
        return
    try:
        _gen_cert_cryptography(cert_file, key_file)
        return
    except ImportError:
        pass
    except Exception as e:
        print(f"cryptography error: {e}")
    try:
        _gen_cert_openssl(cert_file, key_file)
        return
    except Exception as e:
        print(f"openssl error: {e}")
    raise RuntimeError("Cannot generate SSL certificate.")


def _gen_cert_cryptography(cert_file, key_file):
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    import datetime

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, u"PyRemote"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, u"PyRemote"),
        x509.NameAttribute(NameOID.COUNTRY_NAME, u"RU"),
    ])
    now = datetime.datetime.utcnow()
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(now + datetime.timedelta(days=365))
        .add_extension(
            x509.BasicConstraints(ca=True, path_length=None), critical=True
        )
        .sign(key, hashes.SHA256())
    )
    with open(key_file, "wb") as f:
        f.write(key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption()
        ))
    with open(cert_file, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))


def _gen_cert_openssl(cert_file, key_file):
    import subprocess
    subprocess.run([
        "openssl", "req", "-x509", "-newkey", "rsa:2048",
        "-keyout", key_file, "-out", cert_file,
        "-days", "365", "-nodes",
        "-subj", "/CN=PyRemote/O=PyRemote/C=RU"
    ], check=True, capture_output=True)


def get_server_ssl_context():
    _gen_cert()
    cert_file, key_file = _cert_paths()
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=cert_file, keyfile=key_file)
    return ctx


def get_client_ssl_context():
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx
