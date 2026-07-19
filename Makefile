.PHONY: i18n-extract i18n-compile i18n

i18n-extract:
	pybabel extract -F babel.cfg -o alycante/i18n/alycante.pot alycante/
	pybabel update -i alycante/i18n/alycante.pot -d locale -l fr -D django
	cd frontend && npm run i18n:extract

i18n-compile:
	pybabel compile -d locale -D django

i18n: i18n-extract i18n-compile
