# RPA Fichas Incompletas — Epimed (GitHub Actions)

Versão 100% automatizada em nuvem (headless) preparada para rodar no **GitHub Actions**, sem necessidade de interface gráfica ou máquina local ligada.

## Como configurar no GitHub (1 única vez)

1. Crie um repositório **Privado** no GitHub e envie todos os arquivos desta pasta (incluindo a pasta oculta `.github/workflows/executar_robo.yml`).
2. No repositório, acesse **Settings → Secrets and variables → Actions**.
3. Clique em **New repository secret** e cadastre:
   - `EPIMED_EMAIL`: seu e-mail de login na Epimed
   - `EPIMED_SENHA`: sua senha da Epimed
   - `API_KEY_APPS_SCRIPT`: `EPIMED_CHAVE_2026_SEGURA`

## Como executar

- **Automático:** Roda de segunda a sexta-feira às **08:00 (horário de Brasília)**.
- **Manual (sob demanda):** Vá na aba **Actions** do repositório → clique em **RPA Fichas Incompletas - Epimed** → clique em **Run workflow** (você pode escolher o modo, os hospitais e o período).
- **Download dos arquivos gerados:** Ao final de cada execução na aba **Actions**, role até a seção **Artifacts** e baixe `relatorios-epimed-run-X` contendo todos os Excels consolidados, logs e screenshots de debug.
