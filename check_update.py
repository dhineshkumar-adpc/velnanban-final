"""Folder-ல் உள்ள file-கள் கடைசி version-ஆ என்று பார்க்கும்."""
import hashlib, pathlib
FILES = {'app.py': 'd5be8b1045e764d01eb134b3061d4dd15fa320fef31a2020b420462a35896b9a', 'boot.py': '853af0a4abf9960ab6a0c9059a0ffec51513ce193eaee2d9cae9a0c3884028e8', 'keys.py': 'f4850d6e86806a5bb7c079ca0b826ba2a43c5a3d32d2fddbad894d930d1759f3', 'brand.py': '49c2fd872f2024b5ba6de52d8f77b0c328722a38f35c44997d70a83b152e249b', 'preopen.py': 'dd661d421aefb60b9d20bbfa5de4c52553a7a93ff83ba7ee202c557f4c5ab99a', 'forecast.py': 'c0e8dca7f50ceb2827e8928f720c3a83e75a5eae5a86fb17069de3de814ae769', 'fast.py': 'ee382639c61c7ec8efd85cc76bea1d983d3b1d9abdb9e7c8b17f5a00a4507d02', 'ai.py': 'f56259ce49da6b7df448cafeeaaec1669deeca73931524c490652ac075c434c2', 'engine.py': '8e955ad0caacc48b956332f4ca8bd2f30f1e0d7ba81ae6be48cf4a8939d91084', 'brain.py': 'afbac70e7bbd767b84e5d7efcc70da205ebff3c4ca3db102c09c2b4bfdea3de1', 'analysis.py': '830f1a34d7a2febe029a2b653f8200d03e06c740f9cf96f1c1f2e879b009602e', 'petwin.py': '01e084536eeccbc963c540f9a94bd4e74cba7e9719411b3ef74f33dfb99139af', 'angel.py': '796fd6a3e9870c56261c89a4aafc61012ea540ef1e97092edcc757e80ac67a95', 'kite.py': 'ee75a552360bd294a694051a279cac3a27469e7428d2e767a0d2861bb8a27851', 'startup.py': 'b3023792184204c5c69e0bfe57be4641ad362eabf6dc107346e96e4d545856ef', 'lock.py': '6eae24fb39ba417170fb9cb5405deffaf9709b23f873c49887741befe3b70ecd', 'ui/index.html': 'f1fc8e1283962847fcfa4cc042a583d83233de21646ee46afabecba4ec0ec610', 'ui/pet.html': '24862673ec4d451182ad7be6a495820eda8c9dcdb0f6c2a1702b2dd41b3e17a9', 'ui/assets/buddy.js': '8655af488ece99fc9998381eb6b75a97d0d3f5b567416fd525432424f8acfc91', 'requirements.txt': 'c3a8c7ca60d2b8d9cc9a67dc19b9cdbd5615f5d20ec24d935bc45ba01421d90d', 'run.bat': '532c5617bd9fccbd28388b80f96f46d199019199692e28ea7f2ea322c542b23a'}
ROOT = pathlib.Path(__file__).parent
bad = 0
for name, want in FILES.items():
    p = ROOT / name
    got = hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest() if p.exists() else None
    status = "OK" if got == want else ("MISSING" if got is None else "OLD / CHANGED")
    bad += status != "OK"
    print(f"{status:14} {name}")
print("\nALL UPDATED" if not bad else f"\n{bad} FILE UPDATE AAGALA")
