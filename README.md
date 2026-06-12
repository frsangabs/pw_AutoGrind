# Perfect World Classic Bot v1.0

Sistema de automatização de grind para **Perfect World The Classic 1.2.6**.  
Funciona exclusivamente via captura de tela, OCR e envio de teclas — sem leitura de memória.

---

## Estrutura de Pastas

```
pw_bot/
│
├── main.py          # Ponto de entrada — executa o programa
├── ui.py            # Interface gráfica (CustomTkinter)
├── bot.py           # Lógica do bot (roda em thread separada)
├── ocr.py           # Motor de OCR (leitura do nome do alvo)
├── hp_detector.py   # Detecção visual da barra de HP
├── config.py        # Gerenciamento de config.json
├── utils.py         # Seletor de região de tela e helpers
│
├── config.json      # Configuração persistente (gerada automaticamente)
├── requirements.txt # Dependências Python
├── pw_bot.log       # Log de execução (gerado automaticamente)
│
└── assets/          # Pasta reservada para ícones e recursos futuros
```

---

## Instalação

### 1. Python 3.12+

Baixe em https://www.python.org/downloads/  
Durante a instalação, marque **"Add Python to PATH"**.

Verifique:
```
python --version
```

---

### 2. Tesseract OCR (Windows)

O Tesseract é o motor de OCR usado para ler o nome do alvo.

**Download:**  
https://github.com/UB-Mannheim/tesseract/wiki

Versão recomendada: **tesseract-ocr-w64-setup-5.x.x.exe**

**Durante a instalação:**
- Marque o pacote de idioma **Portuguese** e **English**
- Instale em: `C:\Program Files\Tesseract-OCR\`

**Verifique:**
```
tesseract --version
```

Se o Tesseract **não** estiver no PATH do sistema, edite `ocr.py` e informe o caminho:

```python
# Em ocr.py, linha do __init__:
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
```

---

### 3. Dependências Python

No diretório do projeto:

```bash
pip install -r requirements.txt
```

---

## Executando o Programa

```bash
python main.py
```

---

## Configuração Inicial (Primeira Execução)

### Passo 1 — Configurar a Região OCR (Nome do Alvo)

1. Entre no jogo e selecione qualquer monstro com TAB
2. No bot, clique em **"📋 Definir Região OCR (Nome do Alvo)"**
3. A janela do bot sumirá
4. **Arraste o mouse** para selecionar a área da tela onde aparece o nome do alvo selecionado
5. Solte o mouse — a região será salva automaticamente
6. A label exibirá as coordenadas em verde

> **Dica:** Selecione uma região pequena e precisa ao redor apenas do nome, sem incluir elementos desnecessários da UI.

---

### Passo 2 — Configurar a Região HP (Barra de Vida do Alvo)

1. Com um monstro selecionado no jogo
2. Clique em **"❤️ Definir Região HP (Barra de Vida)"**
3. A janela do bot sumirá
4. **Arraste** para selecionar a barra de HP do alvo (a barra vermelha/verde do inimigo)
5. Solte — a região é salva automaticamente

> **Dica:** Selecione exatamente a barra colorida, sem bordas ou texto ao redor.

---

### Passo 3 — Adicionar Monstros à Lista

**Opção A — Captura automática via OCR:**
1. Selecione o monstro desejado no jogo com TAB
2. Clique em **"📷 Capturar Alvo"**
3. O sistema lê o nome via OCR e pede confirmação
4. Confirme para adicionar à lista

**Opção B — Digitação manual:**
1. Clique em **"➕ Adicionar"**
2. Digite o nome exato do monstro
3. Confirme

---

### Passo 4 — Configurar Teclas

Na seção **⌨️ Configuração de Teclas**, preencha:

| Campo | Exemplo | Descrição |
|-------|---------|-----------|
| Tecla de Ataque | `F1` | Habilidade/ataque principal no jogo |
| Tecla de Loot | `F` | Tecla para coletar itens no chão |
| Iniciar Bot | `F8` | Hotkey global para iniciar |
| Parar Bot | `F9` | Hotkey global para parar |

> **Importante:** A tecla **TAB** para seleção de alvo é fixa e não pode ser alterada.

Clique em **"💾 Salvar Teclas"** após configurar.

---

### Passo 5 — Configurar Loot e Temporização

Na seção **🎒 Loot**:
- Marque **"Coletar Loot"** para ativar a coleta automática
- Configure o número de **tentativas de loot** (padrão: 5)

Na seção **⏱️ Temporização**:

| Campo | Padrão | Descrição |
|-------|--------|-----------|
| Intervalo entre TABs | 0.3s | Pausa após cada TAB |
| Tempo mínimo de combate | 1.0s | Espera antes de verificar HP |
| Intervalo de check HP | 0.2s | Frequência de verificação da barra |
| Timeout de combate | 60s | Limite máximo por alvo |
| Ciclos zero para morte | 5 | Verificações consecutivas sem HP para considerar morto |

---

## Usando o Bot

### Iniciar
- Clique no botão **"▶️ INICIAR"**, ou
- Pressione a hotkey configurada (padrão: `F8`)

### Parar
- Clique no botão **"⏹ PARAR"**, ou
- Pressione a hotkey configurada (padrão: `F9`), ou
- Mova o mouse para o canto superior esquerdo da tela (FailSafe do pyautogui)

---

## Fluxo do Bot

```
┌─────────────────────────────────────────────┐
│                Loop Principal               │
│                                             │
│  1. Pressiona TAB                           │
│  2. Aguarda intervalo configurado           │
│  3. Captura região OCR                      │
│  4. Executa OCR → obtém nome               │
│                                             │
│  ┌─ Monstro na lista? ─────────────────┐   │
│  │  NÃO → Loga "ignorado" → volta      │   │
│  │                                     │   │
│  │  SIM → Loga "encontrado"            │   │
│  │     → Pressiona tecla de ataque     │   │
│  │     → Aguarda tempo mínimo          │   │
│  │     → Monitora barra de HP          │   │
│  │                                     │   │
│  │     Enquanto HP > 0:                │   │
│  │       verifica pixels a cada 0.2s  │   │
│  │       (timeout: 60s)                │   │
│  │                                     │   │
│  │     HP = 0 por 5 ciclos?            │   │
│  │       SIM → "Alvo morto"            │   │
│  │         → Executa loot (se ativo)  │   │
│  │         → Volta ao início           │   │
│  └─────────────────────────────────────┘   │
└─────────────────────────────────────────────┘
```

---

## Detecção da Barra de HP

O sistema usa análise de **cor HSV** da região configurada:

- **hp_color_lower**: `[0, 100, 0]` — limite inferior (verde/vermelho)
- **hp_color_upper**: `[80, 255, 255]` — limite superior

Se a barra de HP do seu servidor tiver uma cor diferente (ex.: vermelha), ajuste esses valores no `config.json`:

```json
// Para barra VERMELHA:
"hp_color_lower": [0, 100, 100],
"hp_color_upper": [10, 255, 255]

// Para barra VERDE:
"hp_color_lower": [40, 80, 80],
"hp_color_upper": [80, 255, 255]
```

---

## Arquivo config.json

Todos os dados são salvos automaticamente. Exemplo completo:

```json
{
  "monsters": ["Lobo Cinzento", "Javali Jovem"],
  "attack_key": "F1",
  "loot_key": "F",
  "start_key": "F8",
  "stop_key": "F9",
  "collect_loot": true,
  "loot_attempts": 5,
  "tab_interval": 0.3,
  "combat_wait": 1.0,
  "hp_check_interval": 0.2,
  "hp_timeout": 60,
  "hp_dead_cycles": 5,
  "ocr_region": {"x": 850, "y": 120, "width": 250, "height": 30},
  "hp_region": {"x": 840, "y": 150, "width": 200, "height": 12},
  "hp_color_lower": [0, 100, 0],
  "hp_color_upper": [80, 255, 255]
}
```

---

## Arquitetura do Projeto

| Módulo | Responsabilidade |
|--------|-----------------|
| `main.py` | Bootstrap: instancia Config, BotUI e GrindBot; injeta dependências |
| `config.py` | Lê e escreve `config.json`; expõe propriedades tipadas |
| `ui.py` | Interface gráfica com CustomTkinter; comunicação thread-safe via fila |
| `bot.py` | Loop de grind em thread dedicada; callbacks para log e status |
| `ocr.py` | Captura de região + pré-processamento + pytesseract |
| `hp_detector.py` | Análise HSV de pixels da barra de HP |
| `utils.py` | Seletor visual de região (overlay transparente) |

**Padrões adotados:**
- **Injeção de dependências**: `GrindBot` recebe `Config` e callbacks, sem acessar a UI diretamente
- **Thread-safety**: `BotUI` usa `queue.Queue` + `after()` do Tkinter para atualizações seguras
- **FailSafe**: pyautogui para quando o mouse vai ao canto superior esquerdo
- **Config centralizada**: toda persistência passa por `Config.set()` que salva automaticamente

---

## Possíveis Melhorias Futuras

1. **Detecção de HP próprio** — parar de atacar se o personagem estiver em baixo HP
2. **Uso de poções automático** — ao detectar HP baixo do personagem
3. **Múltiplas skills** — ciclo de habilidades configurável (F1 → F2 → F3)
4. **Anti-AFK** — movimentação aleatória para evitar kick por inatividade
5. **Screenshot de debug** — salvar imagens das regiões OCR/HP para diagnóstico
6. **Perfis** — múltiplas configurações (ex.: perfil por zona/monstro)
7. **Estatísticas** — contador de monstros mortos, experiência estimada por hora
8. **Detecção de drop raro** — OCR na área de loot para identificar itens especiais
9. **Reconexão automática** — detectar desconexão pela tela e reconectar
10. **Suporte a múltiplos monitores** — seleção de monitor ativo

---

## Solução de Problemas

| Problema | Solução |
|---------|---------|
| OCR lê nome errado | Ajuste a região OCR para ser mais precisa; tente em alta resolução |
| Monstro não é reconhecido | Use "Capturar Alvo" com o monstro selecionado; verifique se o nome OCR bate |
| HP não detectado | Ajuste as cores HSV no config.json para a cor da barra no seu servidor |
| Hotkeys não funcionam | Execute o bot como administrador |
| Tesseract não encontrado | Instale e adicione ao PATH, ou configure o caminho em `ocr.py` |
| Bot não inicia | Verifique se a região OCR está configurada; veja o log para erros |
