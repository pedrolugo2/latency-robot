
import random

# --- Configurações do Usuário ---
CHAVE_DE_ACESSO = ""
SEU_USUARIO = "pedrolugo2+toro@gmail.com"
SUA_SENHA = ""


brokers_list = [
      {
    "name": "genial",  
    "id": 50009, 
    "main_account": "",
    "routing_password": "",
    },
  {
    "name": "toro",
    "id": 4303,
    "main_account": "",
    "routing_password": "",
  },
  {
    "name": "clear",  
    "id": 93,
    "main_account": "",
    "routing_password": "",
    },
    # {
    # "name": "btg",
    #   "id": 4306,
    #   "main_account": "",
    #   "routing_password": "",
    #   }
]

def get_shuffled_brokers():
    shuffled = brokers_list[:]
    random.shuffle(shuffled)
    return shuffled

BOLSA = "F"  # 'F' para BMF
INTERVALO_SEGUNDOS = 3000 # 5 minutos
PERCENTUAL_DESCONTO = 0.50 # 20%
QUANTIDADE_CONTRATOS = 1
PROFIT_DLL_PATH = "./DLLs/Win64/ProfitDLL.dll"
