"""Folder-ல் உள்ள file-கள் கடைசி version-ஆ என்று பார்க்கும்."""
import hashlib, pathlib
FILES = {'app.py': '0100097c7b56b02810c9f187b5e005d32b607df23aad7b6a1fd4e23e172d612b', 'keys.py': '4fc267163a02e2576f3d3c5c49ae04f788b292d291de8a2abff469ce95bba576', 'ai.py': '9a9f4715a3767a937b608fecc0ece4f56a76e235a59a1135d93d9d6bc086f8ce', 'engine.py': '84a82bf2c3c27836fe8dc834888ab9b2e919c27d844899081649a94b55b8813e', 'brain.py': '4ac088618ebc2c79c7cf6b53933d7bf909943c7d6c554e4e084ff3585f205155', 'analysis.py': '830f1a34d7a2febe029a2b653f8200d03e06c740f9cf96f1c1f2e879b009602e', 'petwin.py': '75fbc965986ef1e84ad422937deb13fa68825994c2f3cc092a51cd637b9feab8', 'angel.py': '40fa52d022a316a7f6071f2c20ae80ee9134d1fd5ca4d440ae8f4b52ef0d6d60', 'kite.py': 'fb863f970f3604c286efa46a6dafa65e71b1c110a7b98f0a5f098aad472cf41d', 'startup.py': 'b088ba190f50ade26e84b3facf0afaa83da839e032217b137f2996e680685ca2', 'lock.py': '6eae24fb39ba417170fb9cb5405deffaf9709b23f873c49887741befe3b70ecd', 'ui/index.html': 'f1fc8e1283962847fcfa4cc042a583d83233de21646ee46afabecba4ec0ec610', 'ui/pet.html': '24862673ec4d451182ad7be6a495820eda8c9dcdb0f6c2a1702b2dd41b3e17a9', 'ui/assets/buddy.js': '7b1b7955b955a2ffb2562b71b33315e1e81940f2131549927c63cb122642e761', 'requirements.txt': 'c3a8c7ca60d2b8d9cc9a67dc19b9cdbd5615f5d20ec24d935bc45ba01421d90d', 'run.bat': '0ec64521c53d0a01cf55fc0e3dfd305c2b6a686449f3dcd7d4f1eba40162fc2b'}
ROOT = pathlib.Path(__file__).parent
bad = 0
for name, want in FILES.items():
    p = ROOT / name
    got = hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() if p.exists() else None
    status = "OK" if got == want else ("MISSING" if got is None else "OLD / CHANGED")
    bad += status != "OK"
    print(f"{status:14} {name}")
print("\nALL UPDATED" if not bad else f"\n{bad} FILE UPDATE AAGALA")
