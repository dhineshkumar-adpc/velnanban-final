"""Folder-ல் உள்ள file-கள் கடைசி version-ஆ என்று பார்க்கும்."""
import hashlib, pathlib
FILES = {'app.py': '683d4d7e10a76bab8264e76eeb13290ac1c3e847d69bfc36b06219cd6f205b42', 'keys.py': 'e063ea0259a38ddaeda896969dc4d06d168310dc3e9e5c4f8b99264f0c06e09f', 'brand.py': '49c2fd872f2024b5ba6de52d8f77b0c328722a38f35c44997d70a83b152e249b', 'preopen.py': 'dd661d421aefb60b9d20bbfa5de4c52553a7a93ff83ba7ee202c557f4c5ab99a', 'forecast.py': 'dc889e1f3fb63c414e15adc98b1e11f3c3557d73d96067f8dd6a9550dc94862b', 'ai.py': '437fdb41a8cfbf9deb6a6fec146932891f8a4723fd658432705fcb95ba750770', 'engine.py': '8e955ad0caacc48b956332f4ca8bd2f30f1e0d7ba81ae6be48cf4a8939d91084', 'brain.py': 'afbac70e7bbd767b84e5d7efcc70da205ebff3c4ca3db102c09c2b4bfdea3de1', 'analysis.py': '830f1a34d7a2febe029a2b653f8200d03e06c740f9cf96f1c1f2e879b009602e', 'petwin.py': '08fb20e8b31d8a891f8a3dc37f98b9d4fbcd693bf173fceb2baa94e72c55df24', 'angel.py': 'e192c6d233e6129aed97f60538b12085690feb5b61a93b7e62b5d9e5e2d84348', 'kite.py': 'bf960bc4310d3e86f270b7293b8609a2090e7d1b386ae1952b8d02733389769f', 'startup.py': 'b088ba190f50ade26e84b3facf0afaa83da839e032217b137f2996e680685ca2', 'lock.py': '6eae24fb39ba417170fb9cb5405deffaf9709b23f873c49887741befe3b70ecd', 'ui/index.html': 'f1fc8e1283962847fcfa4cc042a583d83233de21646ee46afabecba4ec0ec610', 'ui/pet.html': '24862673ec4d451182ad7be6a495820eda8c9dcdb0f6c2a1702b2dd41b3e17a9', 'ui/assets/buddy.js': '8655af488ece99fc9998381eb6b75a97d0d3f5b567416fd525432424f8acfc91', 'requirements.txt': 'c3a8c7ca60d2b8d9cc9a67dc19b9cdbd5615f5d20ec24d935bc45ba01421d90d', 'run.bat': '0ec64521c53d0a01cf55fc0e3dfd305c2b6a686449f3dcd7d4f1eba40162fc2b'}
ROOT = pathlib.Path(__file__).parent
bad = 0
for name, want in FILES.items():
    p = ROOT / name
    got = hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() if p.exists() else None
    status = "OK" if got == want else ("MISSING" if got is None else "OLD / CHANGED")
    bad += status != "OK"
    print(f"{status:14} {name}")
print("\nALL UPDATED" if not bad else f"\n{bad} FILE UPDATE AAGALA")
