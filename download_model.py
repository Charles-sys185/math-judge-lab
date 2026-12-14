"""Fetch only the public Qwen checkpoint. Verify the LFS digest before use."""
from pathlib import Path
import hashlib, sys, time

HERE = Path(__file__).resolve().parent
TARGET = HERE / "models" / "Qwen3-0.6B-Q8_0.gguf"
URL = "https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/main/" + TARGET.name
EXPECTED = "9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031"
SIZE = 639446688

def verify(path):
    if not path.is_file() or path.stat().st_size != SIZE:
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest() == EXPECTED

def download():
    import requests

    TARGET.parent.mkdir(exist_ok=True)
    if TARGET.exists():
        if not verify(TARGET):
            raise RuntimeError("已有模型文件未通过长度或 SHA-256 校验。")
        print("已校验模型文件")
        return
    tmp = TARGET.with_suffix(".gguf.part")
    for attempt in range(3):
        if verify(tmp):
            break
        pos = tmp.stat().st_size if tmp.exists() else 0
        if pos >= SIZE:
            raise RuntimeError("临时文件校验失败，未加载。")
        try:
            with requests.get(URL, headers={"Range":f"bytes={pos}-"} if pos else {}, stream=True,timeout=(18,70)) as resp:
                if resp.status_code not in (200,206):
                    raise OSError(f"下载请求返回 HTTP {resp.status_code}")
                if resp.status_code==206 and not resp.headers.get("Content-Range","").startswith(f"bytes {pos}-"):
                    raise OSError("返回区间有误")
                mode = "ab" if resp.status_code==206 else "wb"
                with tmp.open(mode) as out:
                    for data in resp.iter_content(chunk_size=1024*1024):
                        out.write(data)
                        if out.tell()//(1024*1024)%64==0:
                            print("下载进度 %.1f%%"%(out.tell()/SIZE*100),flush=True)
        except (OSError,requests.RequestException) as exc:
            print(type(exc).__name__, str(exc).split("?")[0][:75],flush=True)
            time.sleep(attempt+1)
    if not verify(tmp):
        sys.exit("模型下载未完成。再次执行 download_model.py 可续传。")
    tmp.rename(TARGET)
    print("模型文件校验通过，SHA256 =",EXPECTED)

if __name__ == "__main__":
    download()
