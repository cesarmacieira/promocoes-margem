"""Caminhos e regras de separação usadas em todas as etapas."""
from pathlib import Path

RAIZ = Path(__file__).parent
BRUTOS = RAIZ / "data" / "brutos"
PROC = RAIZ / "data" / "processados"
APP = RAIZ / "dados_app"
MODELOS = RAIZ / "modelos"
RELATORIOS = RAIZ / "relatorios"

HF = "https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-LT/resolve/main/data/train.parquet"
CJ = "https://github.com/bradleyboehmke/completejourney/raw/master/data/"

UNIDADE = 10                    # a base guarda a venda dividida por dez
INICIO = "2023-06-05"           # segunda-feira da primeira semana
INICIO_VALIDACAO = "2024-10-07"  # escolhas de modelo: outubro a dezembro de 2024
INICIO_TESTE = "2024-12-30"     # medição final: janeiro a julho de 2025
SEMENTE = 7
GRUPOS = 5                      # cada produto é medido por um modelo que não o viu no treino
EPOCAS = 5
CIDADE_EXEMPLO, PRODUTOS_EXEMPLO, LOJAS_EXEMPLO = 0, 24, 8     # vendas do arquivo de exemplo: fora do treino final
