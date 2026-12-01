# Gera o executável dist\lupa-cx\lupa-cx.exe (Windows).
# Uso:  powershell -ExecutionPolicy Bypass -File build_exe.ps1
# Pré-requisito: pip install -r requirements-dev.txt

$ErrorActionPreference = "Stop"
$python = ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { $python = "python" }

# 1) Ícone e logo (desenhados pelo próprio script)
& $python scripts\gerar_logo.py

# 2) Executável único, sem janela de terminal, com o ícone do Lupa CX
& $python -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name lupa-cx `
    --icon "lupa_cx\assets\logo.ico" `
    --add-data "lupa_cx\templates;lupa_cx\templates" `
    --add-data "lupa_cx\assets;lupa_cx\assets" `
    --add-data "config;config" `
    --add-data "dados;dados" `
    --add-data "exemplos\resultados_demo.json;exemplos" `
    --collect-submodules google.genai `
    lupa_cx_exe.py

# 3) Pasta pronta para usar: exe + critérios editáveis + conversas de exemplo
$destino = "dist\lupa-cx"
New-Item -ItemType Directory -Force $destino | Out-Null
try { Move-Item -Force "dist\lupa-cx.exe" "$destino\lupa-cx.exe" -ErrorAction Stop }
catch { Write-Warning "O lupa-cx.exe antigo está aberto. Feche-o e mova dist\lupa-cx.exe para $destino" }
Copy-Item -Recurse -Force "config" "$destino\config"
Copy-Item -Recurse -Force "dados" "$destino\dados"
Copy-Item -Force ".env.exemplo" "$destino\.env.exemplo"
Copy-Item -Force "README.md" "$destino\README.md"
Copy-Item -Force "README.en.md" "$destino\README.en.md"

# 4) Zip para mandar para alguém ou anexar numa Release do GitHub
$zip = "dist\Lupa-CX-portavel.zip"
if (Test-Path $zip) { Remove-Item $zip }
Compress-Archive -Path "$destino\*" -DestinationPath $zip
Write-Host "Pronto: $destino\lupa-cx.exe  (dois cliques abrem a janela)  |  zip: $zip"
