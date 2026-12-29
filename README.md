# Prime Survivor Log Bot

Bot para Windows que monitora o log da tribo no Roblox, lê o texto da tela por OCR e envia alertas para o Discord.

## Funcionalidades

- Reabre o log periodicamente (tecla `L`) e captura a área escolhida da tela
- Lê o log por OCR e detecta eventos novos pelo dia e horário
- Envia o texto e a imagem do log por webhook do Discord
- Escala os alertas conforme os eventos se acumulam
- Pressiona `0` e `9` a cada 10 minutos para alimentar o personagem
- Tecla `F10` para parar o bot
- Modo de teste para validar o funcionamento sem esperar eventos reais

## Níveis de alerta

| Evento desde o último período calmo | Alerta |
|---|---|
| 1º ao 3º | Mensagem sem menção |
| 4º e 5º | `@here` |
| 6º em diante | `@everyone` e alarme sonoro |

O nível volta a zero após 10 minutos sem eventos novos.

## Tecnologias

- Python com PyQt, seguindo o padrão MVVM
- `ctypes` para teclado, mouse e áudio
- `mss`, OpenCV, NumPy e Pillow para captura e tratamento de imagem
- OCR e `requests` para leitura e envio ao Discord

## Estrutura principal

```
src/
├── assets/          # alarm.wav, log_bot_logo.png
└── core/
    ├── config/
    ├── models/      # imagem, OCR, validação, Discord
    ├── services/    # ctypes_services.py
    └── viewmodels/  # log_bot_view_model.py
```

## Como executar

Requisitos: Windows, Python 3.10 ou superior e o motor de OCR instalado.

```bash
git clone https://github.com/SEU_USUARIO/Prime-Survivor-Log-Bot-ROBLOX.git
cd Prime-Survivor-Log-Bot-ROBLOX
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Como usar

1. Crie um webhook no canal do Discord e informe a URL no aplicativo.
2. Informe o identificador do servidor.
3. Selecione a área do log na tela.
4. Deixe a janela do Roblox em foco e inicie o bot.

Use um canal separado no modo de teste, pois as menções notificam de verdade.

## Gerar o executável

No [auto-py-to-exe](https://pypi.org/project/auto-py-to-exe/), escolha o arquivo principal e, em **Additional Files**, adicione a pasta `src/assets` com destino `src/assets`.

## Segurança

Nunca publique a URL do seu webhook. Quem tiver a URL pode enviar mensagens no seu canal.

## Aviso

Projeto independente, sem vínculo com o Roblox. Automatizar ações pode violar as regras do Roblox ou do jogo e resultar em banimento. Use por sua conta e risco.
