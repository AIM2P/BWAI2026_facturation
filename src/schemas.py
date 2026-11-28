"""Corps de requêtes de l'API (Pydantic). Les noms suivent Interface/src/types/models.ts."""
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict


class _Open(BaseModel):
    model_config = ConfigDict(extra="allow")


class InvoiceItemIn(_Open):
    id: Optional[str] = None
    reference: Optional[str] = None
    designation: str = ""
    quantite: float | int | str | None = 0
    prixUnitaire: float | int | str | None = 0
    tva: float | int | str | None = 0
    remise: float | int | str | None = 0


class InvoiceIn(_Open):
    objet: Optional[str] = None
    dateFacture: Optional[str] = None
    dateEcheance: Optional[str] = None
    clientNom: Optional[str] = None
    fournisseurNom: Optional[str] = None
    conditionsPaiement: Optional[str] = None
    items: list[InvoiceItemIn] = []
    # version affichée à l'écran : refus si la facture a changé entre-temps (validations concurrentes)
    version: Optional[int] = None


class VersionIn(BaseModel):
    version: Optional[int] = None


class EmitIn(BaseModel):
    version: Optional[int] = None
    canal: Literal["courriel", "sms", "whatsapp"] = "courriel"


class LoginIn(BaseModel):
    login: str
    motDePasse: str


class DeliveryLineIn(BaseModel):
    index: Optional[int] = None
    reference: Optional[str] = None
    designation: Optional[str] = None
    quantiteLivree: float | int | str


class DeliveryLinesIn(BaseModel):
    lignes: list[DeliveryLineIn]
    version: Optional[int] = None


class PartnerIn(_Open):
    id: Optional[str] = None
    type: Literal["client", "fournisseur"]
    nom: str
    nif: str = ""
    email: str = ""
    telephone: str = ""
    adresse: str = ""
    ville: str = ""
    categorie: str = ""
    actif: bool = True


class ProductIn(_Open):
    id: Optional[str] = None
    reference: str
    designation: str
    categorie: str = ""
    prixUnitaire: float | int | str
    tva: float | int | str
    unite: str = ""
    actif: bool = True


class InvoiceFromDocumentIn(_Open):
    extraction: Optional[dict] = None


class RejectIn(BaseModel):
    motif: str = ""
    version: Optional[int] = None


class PaymentIn(BaseModel):
    date: Optional[str] = None
    mode: Literal["virement", "especes", "cheque", "mobile_money"] = "virement"
    reference: Optional[str] = None


class AnomalyStatusIn(BaseModel):
    statut: Literal["nouvelle", "corrigee", "acceptee", "rejetee"]


class ReminderApproveIn(BaseModel):
    texte: str


class CreditNoteLineIn(BaseModel):
    ligneId: str
    quantite: float | int | str


class CreditNoteIn(BaseModel):
    motif: str
    # None = avoir total (tout ce qui reste à créditer)
    lignes: Optional[list[CreditNoteLineIn]] = None
    cleIdempotence: Optional[str] = None
