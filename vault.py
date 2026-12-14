"""Local-only encrypted records. No secret is passed on the command line."""
import os
import secrets
from pathlib import Path
from Crypto.Cipher import AES
from Crypto.Protocol.KDF import scrypt
from cpu_worker import _priv_to_address

MAGIC = b'TRX1'
HEADER = 20
SIZE = 12 + 32 + 16

def derive(password, header):
    if len(header) != HEADER or not header.startswith(MAGIC):
        raise ValueError('文件头损坏')
    return scrypt(password.encode('utf8'), header[4:], 32, N=2**17, r=8, p=1)

class Vault:
    def __init__(self, folder, password):
        if len(password) < 12:
            raise ValueError('密码至少 12 位')
        folder = Path(folder)
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = folder / (secrets.token_hex(12) + '.trx')
        self.header = MAGIC + secrets.token_bytes(16)
        self.key = derive(password, self.header)
        self.count = 0
        with os.fdopen(os.open(self.path, os.O_CREAT|os.O_EXCL|os.O_WRONLY, 0o600), 'wb') as f:
            f.write(self.header)

    def save(self, secret, address):
        if len(secret) != 32 or _priv_to_address(secret) != address:
            raise ValueError('地址校验失败')
        nonce = secrets.token_bytes(12)
        cipher = AES.new(self.key, AES.MODE_GCM, nonce=nonce)
        cipher.update(self.header + self.count.to_bytes(8, 'big'))
        data, tag = cipher.encrypt_and_digest(secret)
        with self.path.open('ab') as f:
            if f.tell() != HEADER + SIZE * self.count:
                raise ValueError('文件长度异常')
            f.write(nonce + data + tag)
            f.flush()
            os.fsync(f.fileno())
        self.count += 1


class VaultReader:
    """Keep only the public address index and one unlock key while open."""
    def __init__(self, path, password):
        self.path = Path(path)
        self.addresses = []
        with self.path.open('rb') as f:
            self.header = f.read(HEADER)
            self.key = derive(password, self.header)
            while record := f.read(SIZE):
                self.addresses.append(_priv_to_address(self._decrypt(len(self.addresses), record)))

    def _decrypt(self, index, record):
        if self.key is None or len(record) != SIZE:
            raise ValueError('记录损坏或文件已锁定')
        cipher = AES.new(self.key, AES.MODE_GCM, nonce=record[:12])
        cipher.update(self.header + index.to_bytes(8, 'big'))
        return cipher.decrypt_and_verify(record[12:-16], record[-16:])

    def reveal(self, index):
        if not 0 <= index < len(self.addresses):
            raise ValueError('无效序号')
        with self.path.open('rb') as f:
            if f.read(HEADER) != self.header:
                raise ValueError('文件已更换')
            f.seek(HEADER + index * SIZE)
            secret = self._decrypt(index, f.read(SIZE))
        if _priv_to_address(secret) != self.addresses[index]:
            raise ValueError('地址校验失败')
        return secret

    def close(self):
        self.key = None


def read_records(path, password):
    reader = VaultReader(path, password)
    try:
        for i, address in enumerate(reader.addresses):
            yield address, reader.reveal(i)
    finally:
        reader.close()
