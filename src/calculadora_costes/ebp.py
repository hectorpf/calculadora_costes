"""Nombres y estados de EBP. El contrato de importación se explica en docs/ebp.md."""

from collections import Counter, defaultdict

from .business import search_key

# Los nombres de la API se aceptan aplanados con punto, espacio o guion bajo.
# Los nombres de pantalla son sugerencias corregibles durante la revisión.
PREFERRED = {
    "code": ("Id", "CustomerId", "Code client", "Código del cliente", "Nº de cliente"),
    "erp_id": ("UniqueId", "Identificador único"),
    "name": ("Nombre del cliente", "Razón social del cliente", "Nombre empresa", "Nom", "Raison sociale"),
    "nif": ("CIF o NIF", "NIF del cliente", "NIF / CIF cliente", "CIF cliente"),
    "address": ("MainInvoicingAddress.Address1", "Dirección facturación", "Dirección 1 facturación",
                "Dirección de facturación", "Facturación dirección 1", "Domicilio de facturación", "Adresse 1 facturation"),
    "address2": ("MainInvoicingAddress.Address2", "Dirección 2 facturación", "Dirección 2", "Adresse 2 facturation"),
    "address3": ("MainInvoicingAddress.Address3", "Dirección 3 facturación", "Dirección 3", "Adresse 3 facturation"),
    "address4": ("MainInvoicingAddress.Address4", "Dirección 4 facturación", "Dirección 4", "Adresse 4 facturation"),
    "postal": ("MainInvoicingAddress.ZipCode", "Código postal facturación", "C.P. facturación", "Code postal facturation"),
    "city": ("MainInvoicingAddress.City", "Localidad facturación", "Población facturación", "Ville facturation"),
    "province": ("MainInvoicingAddress.State", "Provincia facturación"),
    "country": ("MainInvoicingAddress.CountryIsoCode", "País facturación"),
    "email": ("MainInvoicingContact.Email", "Email contacto facturación", "Correo electrónico facturación"),
    "phone": ("MainInvoicingContact.Phone", "Teléfono facturación", "Teléfono contacto facturación", "Téléphone facturation"),
    "payment_method": ("SettlementModeCaptionInUserLanguage", "Modo de pago", "Mode de règlement"),
    "ebp_state": ("ActiveState", "Estado", "Estado cliente", "Estado de activación"),
    "ebp_kind": ("ThirdType", "Tipo de tercero", "Tipo de ficha", "Tipo de tercero cliente"),
    "ebp_block": ("IsBlocked", "Bloqueado", "Cliente bloqueado"),
    "ebp_deleted": ("IsDeleted", "Eliminado"),
}
LOOKUP = {search_key(title): key for key, titles in PREFERRED.items() for title in titles}
LINK = {search_key(name) for name in ("CustomerId", "ThirdId", "Código cliente", "Código del cliente",
                                      "Código de cliente", "Código de tercero", "Código tercero", "Code client")}


def recognize(headers):
    keys = {search_key(h) for h in headers}
    return bool(keys & {"activestate", "thirdtype", "maininvoicingaddressaddress1", "maininvoicingcontactemail"}
                or {"uniqueid", "id", "name"} <= keys)


def _flag(value):
    flag = value.strip().casefold()
    if flag in ("sí", "si", "s", "true", "1", "oui", "yes", "verdadero"):
        return True
    if flag in ("no", "n", "false", "0", "non", "falso"):
        return False
    raise ValueError("Revisa si la ficha está bloqueada o eliminada en EBP.")


def apply_state(values, original):
    """Los códigos numéricos solo tienen un significado conocido en las propiedades de la API."""
    raw_type = values.pop("ebp_kind", "")
    kind = search_key(raw_type)
    if raw_type and kind not in ("customer", "cliente", "client", "clienteconfirmado"):
        if not (original.get("ebp_kind") == "thirdtype" and raw_type == "1"):
            raise ValueError("Comprueba el tipo de tercero. Se admiten clientes confirmados de EBP.")
    if "ebp_deleted" in values and _flag(values.pop("ebp_deleted")):
        raise ValueError("La ficha figura como eliminada en EBP. Revisa el origen.")
    blocked = "ebp_block" in values and _flag(values.pop("ebp_block"))
    raw = values.pop("ebp_state", "")
    if raw:
        state = search_key(raw)
        if original["ebp_state"] == "activestate":
            state = {"0":"active", "1":"insleeping", "2":"blocked", "3":"partiallyblocked", "4":"nonpayment"}.get(raw, state)
        if state in ("activo", "activa", "active", "actif"):
            values.setdefault("active", True)
        elif state in ("inactivo", "inactiva", "insleeping", "inactive", "ensommeil", "bloqueado", "bloqueada",
                       "partiallyblocked", "parcialmentebloqueado", "blocked", "nonpayment", "impago", "bloque"):
            values["active"] = False
        else:
            raise ValueError("Estado de EBP sin identificar. Comprueba el estado antes de dar de alta al cliente.")
    if blocked:
        values["active"] = False


def related_by_code(source, mapping):
    """Conserva las sedes y personas por separado de la dirección fiscal. Nunca cruza por nombre."""
    if not source.related:
        return {}
    if "code" not in mapping:
        raise ValueError("Asigna el Código de cliente para enlazar direcciones y contactos de EBP.")
    index = mapping.index("code")
    codes = Counter(row[index].casefold() for _, row in source.rows)
    result = defaultdict(dict)
    for section, listing in source.related.items():
        fields = [i for i, h in enumerate(listing.headers) if search_key(h) in LINK]
        if len(fields) != 1:
            raise ValueError(f"{section} de EBP necesita una sola columna Código de cliente o CustomerId.")
        link = fields[0]
        counts = Counter()
        for number, row in listing.rows:
            code = row[link].casefold()
            if not code or codes[code] != 1:
                raise ValueError(f"{section}, fila {number}. El código de cliente falta, no existe o está repetido en el listado principal.")
            content = " · ".join(f"{h}: {v}" for i, (h, v) in enumerate(zip(listing.headers, row)) if i != link and v)
            if not content:
                raise ValueError(f"{section}, fila {number}. Solo hay un código. Revisa el fichero asociado.")
            counts[code] += 1
            result[code][f"EBP · {section} · {counts[code]}"] = content
    return result


def merge_extra(saved, incoming):
    """El orden de exportación no identifica a una sede o persona de contacto."""
    merged = {**saved, **incoming}
    if not saved or not incoming:
        return merged
    for group in ("Direcciones", "Contactos"):
        prefix = f"EBP · {group} · "
        new = [v for k, v in incoming.items() if k.startswith(prefix)]
        if not new:
            continue
        previous = {k: v for k, v in saved.items() if k.startswith(prefix)}
        if len(new) < len(previous):
            raise ValueError(f"El listado de {group.lower()} trae menos datos que la ficha. Revisa si faltan filas en EBP.")
        if Counter(new) == Counter(previous.values()):
            merged.update(previous)
    return merged
