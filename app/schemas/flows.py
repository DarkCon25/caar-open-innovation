"""Validated request and response contracts for Phase 3 integrations."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class ContractModel(BaseModel):
    """Use camelCase JSON aliases while keeping Python attributes snake_case."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")


class VehicleQuote(ContractModel):
    registration_year: int = Field(alias="registrationYear")
    brand: str = Field(min_length=1)
    model: str = Field(min_length=1)
    fiscal_power: int = Field(alias="fiscalPower")


class DriverQuote(ContractModel):
    birth_date: date = Field(alias="birthDate")
    license_date: date = Field(alias="licenseDate")
    wilaya: str = Field(min_length=1)


class QuoteRequest(ContractModel):
    """The exact Slide 7 quote input contract."""

    model_config = ConfigDict(
        populate_by_name=True,
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "coverage": "TIERS",
                    "vehicle": {
                        "registrationYear": 2022,
                        "brand": "Renault",
                        "model": "Clio",
                        "fiscalPower": 6,
                    },
                    "driver": {
                        "birthDate": "1998-05-10",
                        "licenseDate": "2018-06-15",
                        "wilaya": "Annaba",
                    },
                }
            ]
        },
    )

    coverage: Literal["TIERS", "TOUS_RISQUES"]
    vehicle: VehicleQuote
    driver: DriverQuote


class QuoteResponse(ContractModel):
    """Illustrative response shape defined by Slide 7."""

    quote_id: UUID = Field(alias="quoteId")
    annual_premium: float = Field(alias="annualPremium", ge=0)
    currency: Literal["DZD"]
    valid_until: datetime = Field(alias="validUntil")
    subscription_url: HttpUrl = Field(alias="subscriptionUrl")


class DamagePhotograph(ContractModel):
    reference: str = Field(min_length=1)
    media_type: str = Field(alias="mediaType", pattern=r"^image/")


class DamageAssessmentRequest(ContractModel):
    claim_reference: str = Field(alias="claimReference", min_length=1)
    damage_photographs: list[DamagePhotograph] = Field(alias="damagePhotographs", min_length=1)
    claim_information: dict[str, str] = Field(alias="claimInformation")


class DamageAssessmentResponse(ContractModel):
    assessment_id: UUID = Field(alias="assessmentId")
    claim_reference: str = Field(alias="claimReference")
    damage_assessment: str = Field(alias="damageAssessment")
    estimated_damage: str = Field(alias="estimatedDamage")
    assessment_result: Literal["completed"] = Field(alias="assessmentResult")
    provider: str = "Simulated InsurTech Startup"
    simulated: bool = True


class DrivingIndicators(ContractModel):
    harsh_braking_events: int = Field(alias="harshBrakingEvents", ge=0)
    average_speed_kph: float = Field(alias="averageSpeedKph", ge=0)


class TelematicsRequest(ContractModel):
    vehicle_identifier: str = Field(alias="vehicleIdentifier", min_length=1)
    driving_indicators: DrivingIndicators = Field(alias="drivingIndicators")
    usage_information: dict[str, str] = Field(alias="usageInformation")
    mileage_km: int = Field(alias="mileageKm", ge=0)


class TelematicsRecord(ContractModel):
    record_id: UUID = Field(alias="recordId")
    vehicle_identifier: str = Field(alias="vehicleIdentifier")
    driving_indicators: DrivingIndicators = Field(alias="drivingIndicators")
    usage_information: dict[str, str] = Field(alias="usageInformation")
    mileage_km: int = Field(alias="mileageKm")
    ingestion_status: Literal["accepted"] = Field(alias="ingestionStatus")
    provider: str = "Simulated Car Maker / Telematics Provider"
    simulated: bool = True


class GarageClaimRequest(ContractModel):
    garage_id: str = Field(alias="garageId", min_length=1)
    claim_reference: str = Field(alias="claimReference", min_length=1)
    repair_order_reference: str = Field(alias="repairOrderReference", min_length=1)
    vehicle_identifier: str = Field(alias="vehicleIdentifier", min_length=1)
    repair_description: str = Field(alias="repairDescription", min_length=1)


class GarageClaimResponse(ContractModel):
    declaration_id: UUID = Field(alias="declarationId")
    claim_reference: str = Field(alias="claimReference")
    repair_order_reference: str = Field(alias="repairOrderReference")
    garage_status: Literal["received"] = Field(alias="garageStatus")
    next_step: str = Field(alias="nextStep")
    partner: str = "Garage Network"
    simulated: bool = True


class ExpertReportRequest(ContractModel):
    claim_reference: str = Field(alias="claimReference", min_length=1)
    technical_findings: str = Field(alias="technicalFindings", min_length=5, max_length=2000)
    repair_estimate_dzd: float = Field(alias="repairEstimateDzd", ge=0)


class FlowParticipantValue(ContractModel):
    caar: str
    partner: str


class OpenInnovationFlow(ContractModel):
    """A Slide 6 flow referencing, never redefining, Phase 2 partners."""

    id: str
    direction: Literal["Inbound", "Outbound"]
    partner_ids: tuple[str, ...] = Field(alias="partnerIds")
    partner_name: str = Field(alias="partnerName")
    initiative: str
    service: str
    communication: str
    input_data: tuple[str, ...] = Field(alias="inputData")
    output_data: tuple[str, ...] = Field(alias="outputData")
    value: FlowParticipantValue
    integration_path: str = Field(alias="integrationPath")

