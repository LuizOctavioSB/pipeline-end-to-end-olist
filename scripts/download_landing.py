"""Baixa os CSVs do dataset Olist (Kaggle) para a camada data/01_landing/.

Uso (na raiz do projeto, com o .venv ativo):
    python scripts/download_landing.py           # baixa os arquivos e grava o MANIFEST.json
    python scripts/download_landing.py --verify  # so confere se os arquivos locais nao mudaram

O MANIFEST.json guarda a versao do dataset e o hash SHA-256 de cada arquivo. Ele e versionado
no Git (os CSVs nao), o que permite provar qual versao dos dados gerou os resultados do TCC.
Se o MANIFEST ja existir, o script baixa a MESMA versao registrada nele, para que os
resultados continuem reprodutiveis mesmo que o Kaggle publique uma versao nova.
"""
import argparse
import hashlib
import json
import re
import shutil
import stat
from datetime import datetime, timezone
from pathlib import Path

DATASET = "olistbr/brazilian-ecommerce"
PASTA_PROJETO = Path(__file__).resolve().parents[1]
LANDING = PASTA_PROJETO / "data" / "01_landing"
MANIFEST = LANDING / "MANIFEST.json"

ARQUIVOS = [
    "olist_customers_dataset.csv",
    "olist_geolocation_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_orders_dataset.csv",
    "olist_products_dataset.csv",
    "olist_sellers_dataset.csv",
    "product_category_name_translation.csv",
]


def calcular_sha256(caminho):
    """Hash do arquivo, lido em blocos de 1 MB para nao carregar arquivos grandes inteiros na memoria."""
    h = hashlib.sha256()
    with open(caminho, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def verificar():
    if not MANIFEST.exists():
        print(f"[ERRO] MANIFEST nao encontrado: {MANIFEST}")
        return
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    problemas = 0
    for nome, info in manifest["files"].items():
        caminho = LANDING / nome
        if not caminho.exists():
            print(f"[ERRO] Arquivo ausente: {nome}")
            problemas += 1
        elif calcular_sha256(caminho) != info["sha256"]:
            print(f"[ERRO] Arquivo alterado: {nome}")
            problemas += 1
    if problemas == 0:
        print(f"[OK] Os {len(manifest['files'])} arquivos conferem com o MANIFEST (versao {manifest['version']}).")


def baixar():
    try:
        import kagglehub
    except ImportError:
        print("[ERRO] kagglehub nao instalado. Rode: python -m pip install -r requirements.txt")
        return

    # Reaproveita a versao do MANIFEST, se existir; senao, baixa a mais recente.
    versao = None
    if MANIFEST.exists():
        versao = json.loads(MANIFEST.read_text(encoding="utf-8"))["version"]
    identificador = f"{DATASET}/versions/{versao}" if versao else DATASET
    print(f"Baixando {identificador} ...")

    pasta_cache = Path(kagglehub.dataset_download(identificador))

    # O kagglehub salva em .../versions/<numero>/: e dali que sai a versao baixada.
    encontrado = re.search(r"versions[\\/](\d+)", str(pasta_cache))
    versao_baixada = int(encontrado.group(1)) if encontrado else versao

    LANDING.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for nome in ARQUIVOS:
        # Busca em subpastas porque a estrutura interna do download pode mudar entre versoes.
        origem = next(pasta_cache.rglob(nome), None)
        if origem is None:
            print(f"[ERRO] {nome} nao veio no download. Nada foi registrado.")
            return
        destino = LANDING / nome
        if destino.exists():
            # Versoes anteriores deste script marcavam os CSVs como somente leitura;
            # no Windows, isso impediria sobrescrever o arquivo.
            destino.chmod(stat.S_IWRITE | stat.S_IREAD)
        shutil.copy2(origem, destino)
        hashes[nome] = {"bytes": origem.stat().st_size, "sha256": calcular_sha256(origem)}

    manifest = {
        "dataset": DATASET,
        "version": versao_baixada,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "files": hashes,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[OK] {len(hashes)} arquivos copiados para {LANDING} (versao {versao_baixada}).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Download da camada Landing (Olist/Kaggle).")
    parser.add_argument("--verify", action="store_true", help="apenas confere os arquivos locais")
    args = parser.parse_args()

    if args.verify:
        verificar()
    else:
        baixar()
