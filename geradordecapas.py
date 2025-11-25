import os
import sys
import requests
import re
import io
from PIL import Image, ImageOps

# --- Configurações Globais ---
EXTENSOES_SUPORTADAS = ('.mp3', '.ogg', '.flac', '.wav', '.m4a', '.wma', '.alac')
ITUNES_API_URL = "https://itunes.apple.com/search"

def limpar_tela():
    """Limpa o terminal"""
    os.system('cls' if os.name == 'nt' else 'clear')

class CoverGenerator:
    def __init__(self, root_path, output_name=None, final_size=256, max_covers=4, overwrite=False):
        self.root_path = root_path
        self.output_name = output_name
        self.final_size = final_size
        self.max_covers = max_covers  # Define quantas imagens compõem a capa
        self.overwrite = overwrite
        self.processed_count = 0

    def clean_filename(self, filename):
        name = os.path.splitext(filename)[0]
        name = re.sub(r'^\d+[\s\.\-_]+', '', name)
        name = re.sub(r'\[.*?\]', '', name)
        name = re.sub(r'\(.*?\)', '', name)
        name = name.replace('_', ' ').replace('-', ' ')
        name = re.sub(r'\s+', ' ', name).strip()
        return name

    def search_artwork(self, query):
        if not query: return None
        try:
            params = {'term': query, 'media': 'music', 'entity': 'song', 'limit': 1}
            response = requests.get(ITUNES_API_URL, params=params, timeout=5)
            if response.status_code == 200:
                data = response.json()
                if data['resultCount'] > 0:
                    return data['results'][0]['artworkUrl100'].replace('100x100', '600x600')
        except:
            pass
        return None

    def create_collage(self, image_bytes_list, save_path):
        if not image_bytes_list: return False
        
        total_size = self.final_size
        count = len(image_bytes_list)
        
        # Cria o canvas
        # Se for apenas 1 imagem, não precisamos de fundo preto, pois ela cobrirá tudo
        bg_color = (15, 15, 15)
        collage = Image.new('RGB', (total_size, total_size), color=bg_color)

        # LÓGICA DO GRID
        if self.max_covers == 1:
            # MODO CAPA ÚNICA (Full Size)
            try:
                img = Image.open(io.BytesIO(image_bytes_list[0])).convert('RGB')
                img = ImageOps.fit(img, (total_size, total_size), centering=(0.5, 0.5))
                collage.paste(img, (0, 0))
            except:
                return False
        else:
            # MODO GRID 2x2 (Para 2, 3 ou 4 capas)
            quadrant_size = total_size // 2
            
            for i, img_bytes in enumerate(image_bytes_list):
                if i >= 4: break
                try:
                    img = Image.open(io.BytesIO(img_bytes)).convert('RGB')
                    img = ImageOps.fit(img, (quadrant_size, quadrant_size), centering=(0.5, 0.5))
                    
                    x = (i % 2) * quadrant_size
                    y = (i // 2) * quadrant_size
                    collage.paste(img, (x, y))
                except:
                    continue

        try:
            collage.save(save_path, quality=95)
            return True
        except:
            return False

    def process_folder(self, folder_path):
        # Define nome
        if self.output_name is None:
            folder_name = os.path.basename(folder_path)
            final_name = f"{folder_name}.jpg"
        else:
            final_name = self.output_name

        output_file = os.path.join(folder_path, final_name)

        if os.path.exists(output_file) and not self.overwrite:
            return 

        audio_files = [f for f in os.listdir(folder_path) 
                       if f.lower().endswith(EXTENSOES_SUPORTADAS)]

        if not audio_files:
            return

        print(f"Processando: {os.path.basename(folder_path)}...")
        
        # Seleciona apenas o número máximo definido pelo usuário
        selected_files = audio_files[:self.max_covers]
        downloaded_images = []

        for audio in selected_files:
            search_term = self.clean_filename(audio)
            url = self.search_artwork(search_term)
            if url:
                try:
                    img_data = requests.get(url, timeout=10).content
                    downloaded_images.append(img_data)
                    
                    # OTIMIZAÇÃO: Se o usuário quer só 1 capa, paramos no primeiro sucesso
                    if self.max_covers == 1:
                        break 
                except:
                    pass
        
        if downloaded_images:
            if self.create_collage(downloaded_images, output_file):
                print(f"  -> [OK] Capa criada ({len(downloaded_images)} imagens).")
                self.processed_count += 1
            else:
                print("  -> [X] Erro ao salvar.")
        else:
            print("  -> [!] Nenhuma arte encontrada.")

    def run(self):
        print(f"\nIniciando varredura em: {self.root_path}")
        print("-" * 50)
        
        for root, dirs, files in os.walk(self.root_path):
            if any(f.lower().endswith(EXTENSOES_SUPORTADAS) for f in files):
                self.process_folder(root)

        print("-" * 50)
        print(f"Concluído! Total processado: {self.processed_count}")

# --- Funções de Menu ---

def obter_caminho():
    print("\n--- 1. DIRETÓRIO ---")
    print("Deixe em BRANCO para usar a pasta atual.")
    path = input("Caminho: ").strip().replace('"', '')
    if not path: return os.getcwd()
    if not os.path.exists(path):
        print("\n[ERRO] Caminho inválido.")
        return None
    return path

def obter_nome_arquivo():
    print("\n--- 2. NOME DO ARQUIVO ---")
    print("Deixe em BRANCO para usar o NOME DA PASTA (ex: 'Rock.jpg').")
    print("Digite 'folder' para criar 'folder.jpg' (Padrão Windows).")
    name = input("Nome: ").strip()
    if not name: return None
    base, ext = os.path.splitext(name)
    return base + ".jpg"

def obter_tamanho():
    print("\n--- 3. TAMANHO (Resolução) ---")
    print("Ex: 256, 500, 1000. (Padrão: 256)")
    val = input("Pixels: ").strip()
    if not val: return 256
    try:
        return max(50, int(val))
    except:
        return 256

def obter_qtd_capas():
    print("\n--- 4. ESTILO DA CAPA ---")
    print("1 - Capa Única (Pega a 1ª música e preenche tudo)")
    print("4 - Mosaico (Cria um Grid 2x2 com até 4 músicas)")
    print("Padrão: 4")
    
    val = input("Quantidade (1-4): ").strip()
    if not val: return 4
    try:
        qtd = int(val)
        if 1 <= qtd <= 4:
            return qtd
        else:
            print("  -> Valor inválido. Usando 4.")
            return 4
    except:
        return 4

def main():
    while True:
        limpar_tela()
        print("==========================================")
        print("   GERADOR DE CAPAS v5.0 (Final)          ")
        print("==========================================")
        print("1. Gerar capas (Pular existentes)")
        print("2. Forçar recriação (Sobrescrever)")
        print("0. Sair")
        print("==========================================")
        
        opcao = input("Opção: ")

        if opcao == '0':
            break
            
        elif opcao in ['1', '2']:
            # 1. Caminho
            path = obter_caminho()
            if not path:
                input("Enter para voltar..."); continue

            # 2. Nome
            output_name = obter_nome_arquivo()

            # 3. Tamanho
            final_size = obter_tamanho()
            
            # 4. Quantidade (NOVO)
            max_covers = obter_qtd_capas()
            
            # 5. Executar
            overwrite = True if opcao == '2' else False
            
            try:
                generator = CoverGenerator(path, output_name, final_size, max_covers, overwrite)
                generator.run()
            except Exception as e:
                print(f"\nErro crítico: {e}")
            
            input("\nProcesso finalizado. Enter para voltar...")
            
        else:
            input("\nOpção inválida! Enter para tentar novamente...")

if __name__ == "__main__":
    try:
        import requests
        from PIL import Image
        main()
    except ImportError:
        print("Instale as dependências: pip install requests pillow")
        input()
