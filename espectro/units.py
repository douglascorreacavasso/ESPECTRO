UNITS=('normalizado','unidades','V','mV','Pa','pontos')
DOMAINS=('matematico','numerico_offline')
def validate_unit(unit,domain):
    if unit not in UNITS or domain not in DOMAINS:raise ValueError('Unidade/domínio não reconhecidos; sem conversões implícitas')
def psd_unit(unit):return f'{unit}²/Hz'
def spectrum_unit(unit):return f'{unit}²'
