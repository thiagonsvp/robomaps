# RoboMaps

Aplicação local de prospecção que pesquisa empresas no Google Maps, mantém o histórico em SQLite e exporta leads para CSV, Excel e PDF.

## Instalação no Windows

1. Tenha Python 3.11 ou superior e Google Chrome instalados.
2. Execute `setup.bat` uma vez.
3. Execute `run_crm.bat`.
4. Abra <http://127.0.0.1:5000>.

O banco é criado automaticamente em `instance/crm.db`. Ele permanece somente no computador e não é enviado ao Git.

## Execução manual

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe migrate_db.py
.\.venv\Scripts\python.exe app.py
```

## Testes

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Os testes não acessam o Google Maps. Para testar a coleta real, faça uma busca pequena pela interface. A estrutura visual do Google Maps pode mudar; nesse caso, os seletores em `scraper.py` precisarão ser atualizados.

## Observações

- Somente celulares brasileiros com DDD e nono dígito são armazenados.
- As buscas são processadas uma de cada vez para evitar múltiplos Chromes e conflitos no SQLite.
- Use apenas em ambiente local. Se o serviço for publicado em rede, configure autenticação e uma `SECRET_KEY` própria.
- Respeite os termos do serviço consultado e a legislação aplicável ao tratamento e ao contato de leads.
