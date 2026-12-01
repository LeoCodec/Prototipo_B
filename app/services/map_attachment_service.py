from pathlib import Path
from io import BytesIO
import tempfile, os, warnings
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES=5*1024*1024
MAX_PIXELS=20_000_000

def attachment_path(instance_path, study_id):
    return Path(instance_path)/"map_attachments"/f"study_{int(study_id)}.jpg"

def save_attachment(path, upload):
    if upload is None: raise ValueError("Seleccione una imagen.")
    raw=upload.stream.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES: raise ValueError("La imagen debe pesar menos de 5 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(raw)) as im:
                if im.format not in {"PNG","JPEG","WEBP"} or im.width*im.height>MAX_PIXELS or getattr(im,"is_animated",False):
                    raise ValueError("Utilice PNG, JPG o WebP no animado de hasta 20 megapíxeles.")
                im=ImageOps.exif_transpose(im)
                im.thumbnail((1600,1600))
                im=im.convert("RGB")
                output=BytesIO()
                im.save(output,"JPEG",quality=80,optimize=True)
    except (OSError,Image.DecompressionBombError,Image.DecompressionBombWarning,UnidentifiedImageError) as exc:
        raise ValueError("La imagen no es válida.") from exc
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,suffix=".tmp")
    try:
        with os.fdopen(fd,"wb") as f: f.write(output.getvalue())
        os.replace(tmp,path)
    finally:
        Path(tmp).unlink(missing_ok=True)
