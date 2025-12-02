import re
from django.core.exceptions import ValidationError

def clean_rut(rut):
    """Limpia el RUT, quitando puntos y guiones, y convierte a mayúsculas el DV."""
    # Eliminar espacios, puntos y guiones
    rut = str(rut).strip().replace('.', '').replace('-', '').upper()
    return rut

def validate_rut_chileno(value):
    """Valida el formato y el dígito verificador del RUT chileno.
    
    Permite RUTs especiales para clientes web con formato WEB-XXXXXXXX
    """
    rut = clean_rut(value)
    
    # Permitir RUTs especiales para clientes web (formato: WEB-XXXXXXXX)
    if rut.startswith('WEB'):
        # Solo validar que tenga el formato correcto
        if re.match(r'^WEB[A-Z0-9]{8}$', rut):
            return  # Válido para cliente web
        raise ValidationError('Formato de identificador web inválido.')
    
    # 1. Validar formato básico (ej: 12345678K)
    if not re.match(r'^\d{7,8}[0-9K]$', rut):
        raise ValidationError('El formato del RUT debe ser, por ejemplo: 12345678-K o 12.345.678-K.')

    rut_cuerpo = rut[:-1]
    dv_esperado = rut[-1]

    # 2. Calcular Dígito Verificador
    revertido = rut_cuerpo[::-1]
    multiplicador = 2
    suma = 0
    
    for digito in revertido:
        suma += int(digito) * multiplicador
        multiplicador += 1
        if multiplicador == 8:
            multiplicador = 2

    resto = suma % 11
    dv_calculado = 11 - resto
    
    if dv_calculado == 11:
        dv_obtenido = '0'
    elif dv_calculado == 10:
        dv_obtenido = 'K'
    else:
        dv_obtenido = str(dv_calculado)

    # 3. Comparar DV
    if dv_obtenido != dv_esperado:
        raise ValidationError(f'RUT inválido. El dígito verificador correcto para {rut_cuerpo} es {dv_obtenido}.')