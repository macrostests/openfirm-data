"""Floride : accès public publié par l'État (dos.fl.gov, Data Downloads, identifiant « Public »). Noms, tailles et longueur des lignes seulement."""
import paramiko
t = paramiko.Transport(("sftp.floridados.gov", 22)); t.connect(username="Public", password="PubAccess1845!")
s = paramiko.SFTPClient.from_transport(t)
for d in ("doc/quarterly/cor", "doc/Quarterly/Cor", "doc/quarterly", "doc"):
    try:
        print("@", d, [(x.filename, x.st_size) for x in s.listdir_attr(d)][:30], flush=True)
    except OSError as e:
        print("@", d, type(e).__name__)
