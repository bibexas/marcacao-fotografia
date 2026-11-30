from pathlib import Path

from flask import current_app, url_for

# Pasta onde ficam as fotografias reais do site (static/img/fotos)
PASTA_FOTOS = Path("img") / "fotos"
EXTENSOES = (".webp", ".jpg", ".jpeg", ".png")


# Devolver o URL da fotografia com este nome, ou None se ainda não existir.
# Basta copiar, por exemplo, "hero.jpg" para static/img/fotos para a moldura
# correspondente passar a mostrar a fotografia.
def url_foto(nome: str) -> str | None:
    pasta = Path(current_app.static_folder) / PASTA_FOTOS
    for extensao in EXTENSOES:
        ficheiro = pasta / f"{nome}{extensao}"
        if ficheiro.is_file():
            versao = int(ficheiro.stat().st_mtime)
            return url_for("static", filename=f"{PASTA_FOTOS.as_posix()}/{ficheiro.name}", v=versao)
    return None
