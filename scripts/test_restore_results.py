import hashlib,io,json,tarfile,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import restore_results

class RestoreArchiveTests(unittest.TestCase):
    def test_empty_parts_list_means_unsplit_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);prefix='project/results/example';payload=b'original\r\nbytes\r\n'
            manifest=dict(prefix=prefix,files={'result.txt':dict(bytes=len(payload),sha256=hashlib.sha256(payload).hexdigest())})
            archive=root/'example.tar.xz'
            with tarfile.open(archive,'w:xz') as tf:
                for name,data in [(prefix+'/_archive_manifest.json',json.dumps(manifest).encode()),(prefix+'/result.txt',payload)]:
                    info=tarfile.TarInfo(name);info.size=len(data);tf.addfile(info,io.BytesIO(data))
            entry=dict(archive=archive.name,prefix=prefix,parts=[],sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),files=1,category='project',experiment='example')
            with patch.object(restore_results,'ROOT',root):restore_results.restore(entry,root/'restored')
            self.assertEqual((root/'restored'/prefix/'result.txt').read_bytes(),payload)

    def test_invalid_part_hash_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'part001').write_bytes(b'corrupt')
            entry=dict(archive='example.tar.xz',prefix='project/results/example',parts=[dict(path='part001',bytes=7,sha256='0'*64)],sha256='0'*64)
            with patch.object(restore_results,'ROOT',root),self.assertRaisesRegex(ValueError,'Part checksum mismatch'):
                restore_results.restore(entry,root/'restored')

if __name__=='__main__':unittest.main()
