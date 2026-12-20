"""Offline English wake phrase. Only install() can access the network."""
from hashlib import sha256
from pathlib import Path
import tarfile

PACK = "hey-orbit-v1"
MODEL = "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"
URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/" + MODEL + ".tar.bz2"
DIGEST = "f170013b4716e41b62b9bfd809687c207cef798ef9bc6534d524e17af9b6561a"
FILES = {
    "encoder": (4807159, "1e721676515bcd42a186979733981213c66c80db680e1cc582dfedf3be76e678"),
    "decoder": (277985, "e40ff43297abe815e8898494c17e71bba2152d9d40fa3eb803f75d0f7533329a"),
    "joiner": (163380, "eae9da0c7e1e6c6a3f4cc42d167899c388f6c6701b94cb96320e4f55df79624c"),
    "tokens": (5006, "fd2ded4050a55d2b1578870ba8697d02371980217806b7558bd0a5cc60f3ba53"),
}
PHRASE = "▁HE Y ▁OR B IT @orbit\n".encode()
# Include split word boundaries heard with different accents. Never register
# "Orbit" alone, since the assistant often says its own name.
ALTERNATES = "/".join(f"▁HE Y {tail} @orbit" for tail in (
    "▁OR ▁B IT", "▁ARE ▁B IT", "▁OUR B IT", "▁OR ▁BI T"))


def files(folder):
    return {key: Path(folder) / (key + (".txt" if key == "tokens" else ".onnx")) for key in FILES}


def ready(folder, verify=False):
    try:
        for key, path in files(folder).items():
            size, digest = FILES[key]
            if path.stat().st_size != size or verify and sha256(path.read_bytes()).hexdigest() != digest:
                return False
        return (Path(folder) / "phrase.txt").read_bytes() == PHRASE
    except OSError:
        return False


def unpack(folder, archive):
    folder = Path(folder)
    if sha256(Path(archive).read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Wake model checksum mismatch.")
    folder.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive, "r:bz2") as tar:
        for key, dest in files(folder).items():
            name = "tokens.txt" if key == "tokens" else key + "-epoch-12-avg-2-chunk-16-left-64.int8.onnx"
            data = tar.extractfile(MODEL + "/" + name).read()
            if (len(data), sha256(data).hexdigest()) != FILES[key]:
                raise ValueError("Invalid model file.")
            tmp = dest.with_suffix(".part")
            tmp.write_bytes(data)
            tmp.replace(dest)
    (folder / "phrase.txt").write_bytes(PHRASE)


def install(folder, progress):
    import requests
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    archive = folder / "model.part"
    try:
        with requests.get(URL, stream=True, timeout=(8, 30)) as response, archive.open("wb") as out:
            response.raise_for_status()
            for chunk in response.iter_content(524288):
                if out.tell() + len(chunk) > 17626723:
                    raise ValueError("Oversized model.")
                out.write(chunk)
                progress(f"Wake phrase · {out.tell() / 1e6:.1f} / 17.6 MB")
        unpack(folder, archive)
    finally:
        archive.unlink(missing_ok=True)


class Keyword:
    def __init__(self, folder):
        if not ready(folder, verify=True):
            raise ValueError("Install the wake model in Voice settings.")
        import sherpa_onnx
        self.engine = sherpa_onnx.KeywordSpotter(
            **{k: str(p) for k, p in files(folder).items()},
            keywords_file=str(Path(folder) / "phrase.txt"), num_threads=1,
            keywords_score=2.3, keywords_threshold=0.10, num_trailing_blanks=1)
        self.reset()

    def reset(self):
        self.stream = self.engine.create_stream(ALTERNATES)

    def feed(self, samples):
        self.stream.accept_waveform(16000, samples)
        while self.engine.is_ready(self.stream):
            self.engine.decode_stream(self.stream)
            if self.engine.get_result(self.stream):
                self.reset()
                return True
        return False
