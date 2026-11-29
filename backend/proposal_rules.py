"""Client-specific pricing adjustments, separate from the reference labor model."""

from decimal import Decimal
from html import escape

from pydantic import BaseModel, Field


class PlanningInputs(BaseModel):
    setup: float | None = Field(default=None, ge=0, le=1000000)
    error: float | None = Field(default=None, ge=0, le=1000000)
    warning: float | None = Field(default=None, ge=0, le=1000000)
    device: float | None = Field(default=None, ge=0, le=1000000)
    validation: float | None = Field(default=None, ge=0, le=1000000)
    rate: float | None = Field(default=None, ge=0, le=1000000)

    def apply(self, policy):
        names = {"setup": "setup_hours", "device": "hours_per_affected_device",
                 "validation": "validation_hours", "rate": "planning_rate_brl"}
        for name, value in self.model_dump(exclude_none=True).items():
            if name in names:
                policy[names[name]] = value
            else:
                policy["hours_by_status"][name.capitalize()] = value
        return policy


class DeviceCharge(BaseModel):
    kpi: str = Field(min_length=1)
    brl_per_device: Decimal = Field(default=Decimal(0), ge=0, max_digits=15, decimal_places=2)

    effort_factor: Decimal | None = Field(default=None, gt=0, max_digits=8, decimal_places=4)


def proposal_charges(kpis, saved, temporary):
    rules = {rule["kpi"]: (DeviceCharge(**rule), "Regra salva") for rule in saved}
    for rule in temporary:
        rules[rule.kpi] = (rule, "Somente nesta proposta")
    findings = {k["name"]: k for k in kpis["kpis"] if k["result"] in {"Error", "Warning"}}
    charges = []
    for name, (rule, origin) in rules.items():
        finding = findings.get(name)
        if not finding:
            if origin == "Somente nesta proposta":
                raise ValueError(f"Desvio ausente na planilha: {name}")
            continue
        devices = finding["device_results"].get(finding["result"], 0)
        charges.append({"kpi": name, "origin": origin, "devices": devices, "source": finding["source"],
                        "effort_factor": str(rule.effort_factor) if rule.effort_factor else None, "unit_brl": str(rule.brl_per_device), "amount_brl": str(devices * rule.brl_per_device)})
    return charges


def charge_panel(charges):
    if not charges:
        return ""
    def money(value):
        return "R$ " + format(Decimal(value), ",.2f").translate(str.maketrans(",.", ".,"))
    items = []
    for charge in charges:
        source = charge["source"]
        items.append(f"<li><strong>{escape(charge['kpi'])}</strong> · {charge['devices']} × {money(charge['unit_brl'])}"
                     f" = {money(charge['amount_brl'])}<br><small>{charge['origin']} · {escape(source['file'])}, "
                     f"linha {source['row']} · fator de esforço {charge['effort_factor'] or 'de referência'}</small></li>")
    return "<section class='panel'><h2>Custos adicionais por equipamento</h2><ul>" + "".join(items) + "</ul></section>"
