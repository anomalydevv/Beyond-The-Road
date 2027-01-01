"""Dustbound internet rooms. The public certificate is the only trusted server."""
import ssl

ADDRESS = "185.158.151.79"
PORT = 41739
CERTIFICATE = """-----BEGIN CERTIFICATE-----
MIIBjTCCATSgAwIBAgIUfw8sDIYkPRtdSrIcjd03sCXyozYwCgYIKoZIzj0EAwIw
FDESMBAGA1UEAwwJZHVzdGJvdW5kMB4XDTI3MDEwMTEwMTE1MFoXDTM2MTIyOTEw
MTE1MFowFDESMBAGA1UEAwwJZHVzdGJvdW5kMFkwEwYHKoZIzj0CAQYIKoZIzj0D
AQcDQgAEW7Z2k+1B/KA+/Cc0rPinLsZPMjd/n+cbKmZoVmx9KRotcTqcQ6j5FJfE
cj6EU+Sf9bHmOXZskYhr8sCKU2wzUqNkMGIwHQYDVR0OBBYEFBR/v+XB9hnKOEce
pWbs5YUwoeQzMB8GA1UdIwQYMBaAFBR/v+XB9hnKOEcepWbs5YUwoeQzMA8GA1Ud
EwEB/wQFMAMBAf8wDwYDVR0RBAgwBocEuZ6XTzAKBggqhkjOPQQDAgNHADBEAiBc
/FRtUeILVshRgMrSCFPcOyuV9Mrf3v28ipiHT6eVBAIgeN7ettbBVjM+mLPFXDWQ
F9Vg8JqCTi943/TEBYwkelE=
-----END CERTIFICATE-----"""


def secure(sock):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_verify_locations(cadata=CERTIFICATE)
    return ctx.wrap_socket(sock, server_hostname=ADDRESS, do_handshake_on_connect=False)
