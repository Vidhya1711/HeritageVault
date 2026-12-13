"""Realistic sample data and idempotent seeding for HeritageVault.

The seed is deterministic (fixed random seed) and runs inside a single
transaction. It refuses to insert a second copy of the sample collection:
if the ``artifacts`` table already contains rows, seeding is skipped unless
``force=True`` is explicitly requested.
"""

from __future__ import annotations

import logging
import random
import sqlite3
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import config
import database

logger = logging.getLogger(__name__)

SEED_RANDOM = 2026
_DELETE_ORDER = (
    "exhibition_artifacts",
    "restoration_records",
    "conservation_records",
    "visitors",
    "exhibitions",
    "artifacts",
)


@dataclass(frozen=True)
class SeedReport:
    """Outcome of a seeding attempt."""

    seeded: bool
    message: str
    counts: dict[str, int] = field(default_factory=dict)

    @property
    def skipped(self) -> bool:
        return not self.seeded and "already" in self.message.lower()


def _iso(day_offset: int) -> str:
    """Return an ISO date relative to today (negative = in the past)."""
    return (date.today() + timedelta(days=day_offset)).isoformat()


def _date_range(start_offset: int, end_offset: int) -> tuple[date, date]:
    today = date.today()
    return today + timedelta(days=start_offset), today + timedelta(days=end_offset)


# ---------------------------------------------------------------------------
# 1. Artifacts — 28 records across ten categories and five condition levels
# ---------------------------------------------------------------------------
def _artifact_rows() -> list[dict[str, Any]]:
    rows = [
        dict(
            accession_number="HV-0001",
            name="Bronze Bust of Emperor Hadrian",
            category="Sculpture",
            material="Cast bronze",
            origin="Roman Empire",
            period="Imperial Rome",
            year_created="117–138 CE",
            creator="Unknown Roman workshop",
            description=(
                "Over-life-size portrait bust of Hadrian with a laurel wreath. "
                "The surface preserves an even brown patina with traces of inlay "
                "in the eyes."
            ),
            dimensions="H 68 cm × W 44 cm × D 30 cm",
            acquisition_date="1998-04-12",
            acquisition_source="Purchased from the Contini collection, Rome",
            storage_location="Gallery A — Roman Sculpture",
            condition_status="Good",
            condition_notes="Stable bronze; minor nicks on the left shoulder.",
            inspection_days_ago=40,
            inspection_interval_days=180,
            estimated_value=850000,
            insurance_value=1200000,
            is_on_display=1,
        ),
        dict(
            accession_number="HV-0002",
            name="The Garden of Delights: A Mughal Miniature",
            category="Painting",
            material="Pigment and gold on paper",
            origin="Mughal India",
            period="Mughal Empire",
            year_created="c. 1650",
            creator="Attributed to the workshop of Payag",
            description=(
                "A courtly garden scene with musicians beside a marble fountain, "
                "framed by a gold-sprinkled border."
            ),
            dimensions="32 × 21 cm (folio)",
            acquisition_date="2005-09-03",
            acquisition_source="Bequest of the Sen family",
            storage_location="Paper Store — Bay 3",
            condition_status="Fair",
            condition_notes=(
                "Pigment flaking along the upper margin; silk border separating."
            ),
            inspection_days_ago=210,
            inspection_interval_days=120,
            estimated_value=320000,
            insurance_value=450000,
            is_on_display=0,
        ),
        dict(
            accession_number="HV-0003",
            name="Codex Aureus Fragment",
            category="Manuscript",
            material="Vellum, iron-gall ink and gold leaf",
            origin="Byzantine Empire",
            period="Middle Byzantine",
            year_created="9th century",
            creator="Unknown scriptorium",
            description=(
                "Three illuminated quires from a Gospel lectionary, with gold "
                "initials on purple-dyed vellum."
            ),
            dimensions="28 × 20 cm (folio)",
            acquisition_date="1972-11-18",
            acquisition_source="Transferred from the diocesan archive",
            storage_location="Vault 1 — Manuscripts",
            condition_status="Critical",
            condition_notes=(
                "Active ink corrosion and flaking gold; pages must remain in "
                "climate-controlled storage."
            ),
            inspection_days_ago=320,
            inspection_interval_days=90,
            estimated_value=980000,
            insurance_value=1500000,
            is_on_display=0,
        ),
        dict(
            accession_number="HV-0004",
            name="Ottoman Silk Kaftan",
            category="Textile",
            material="Silk and metallic thread",
            origin="Ottoman Empire",
            period="Classical Ottoman",
            year_created="16th century",
            creator="Imperial workshop",
            description=(
                "Child's ceremonial kaftan woven with silver-thread chevrons and "
                "lined in blue cotton."
            ),
            dimensions="L 92 cm × W 110 cm",
            acquisition_date="2011-02-20",
            acquisition_source="Gift of the Atelier Yildiz",
            storage_location="Textile Store — Cabinet 2",
            condition_status="Poor",
            condition_notes=(
                "Silk splits at both shoulders; metallic thread oxidised and "
                "embrittled."
            ),
            inspection_days_ago=150,
            inspection_interval_days=120,
            estimated_value=280000,
            insurance_value=400000,
            is_on_display=1,
        ),
        dict(
            accession_number="HV-0005",
            name="Attic Black-Figure Amphora",
            category="Ceramics",
            material="Terracotta",
            origin="Ancient Greece",
            period="Archaic Greek",
            year_created="c. 520 BCE",
            creator="Circle of Exekias",
            description=(
                "Storage amphora depicting Herakles and the Nemean lion, signed "
                "with a potter's dipinto beneath the foot."
            ),
            dimensions="H 41 cm × Diam. 26 cm",
            acquisition_date="1988-06-30",
            acquisition_source="Purchased at Sotheby's, London",
            storage_location="Gallery B — Mediterranean Antiquities",
            condition_status="Good",
            condition_notes=(
                "Hairline crack at the rim, stable; surface deposits along the foot."
            ),
            inspection_days_ago=60,
            inspection_interval_days=180,
            estimated_value=420000,
            insurance_value=600000,
            is_on_display=0,
        ),
        dict(
            accession_number="HV-0006",
            name="Chola Bronze Nataraja",
            category="Sculpture",
            material="Lost-wax bronze",
            origin="Tamil Nadu, India",
            period="Chola dynasty",
            year_created="11th century",
            creator="Unknown sthapati",
            description=(
                "Shiva as Lord of the Dance within a flaming aureole, cast in the "
                "classic Chola lost-wax tradition."
            ),
            dimensions="H 96 cm × W 72 cm",
            acquisition_date="1994-08-15",
            acquisition_source="Purchased from a private collection, Chennai",
            storage_location="Gallery C — Sacred Arts of Asia",
            condition_status="Excellent",
            condition_notes="Exceptional patina; very minor wear at the base.",
            inspection_days_ago=30,
            inspection_interval_days=180,
            estimated_value=1800000,
            insurance_value=2500000,
            is_on_display=1,
        ),
        dict(
            accession_number="HV-0007",
            name="Renaissance Maiolica Charger",
            category="Ceramics",
            material="Tin-glazed earthenware",
            origin="Urbino, Italy",
            period="Italian Renaissance",
            year_created="c. 1530",
            creator="Workshop of Nicola da Urbino",
            description=(
                "Large istoriato charger showing the Triumph of Galatea, painted "
                "in cobalt, ochre and manganese."
            ),
            dimensions="Diam. 43 cm",
            acquisition_date="2001-10-05",
            acquisition_source="Bequest of Eleanor Whitfield",
            storage_location="Gallery D — European Decorative Arts",
            condition_status="Fair",
            condition_notes=(
                "Glaze losses on the reverse; an old restoration is visible at "
                "the rim."
            ),
            inspection_days_ago=190,
            inspection_interval_days=180,
            estimated_value=190000,
            insurance_value=260000,
            is_on_display=0,
        ),
        dict(
            accession_number="HV-0008",
            name="Gilded Book Cover of the Psalter",
            category="Metalwork",
            material="Gilded silver and garnet",
            origin="Limoges, France",
            period="Medieval Europe",
            year_created="13th century",
            creator="Unknown Limoges workshop",
            description=(
                "Reliquary book cover in repoussé silver with a central garnet "
                "cabochon and four evangelist roundels."
            ),
            dimensions="24 × 16 cm",
            acquisition_date="1965-03-22",
            acquisition_source="Gift of the Duchy of Cornwall",
            storage_location="Vault 2 — Metalwork",
            condition_status="Good",
            condition_notes=(
                "Gilding worn on the high points; one 19th-century garnet "
                "replacement."
            ),
            inspection_days_ago=100,
            inspection_interval_days=240,
            estimated_value=650000,
            insurance_value=900000,
            is_on_display=0,
        ),
        dict(
            accession_number="HV-0009",
            name="Garden Compartment Carpet",
            category="Textile",
            material="Wool and silk",
            origin="Safavid Persia",
            period="Safavid dynasty",
            year_created="17th century",
            creator="Unknown workshop, Isfahan",
            description=(
                "Palace carpet with a compartmented garden design, silk highlights "
                "and an indigo border."
            ),
            dimensions="420 × 310 cm",
            acquisition_date="2008-05-14",
            acquisition_source="Purchased from the Halim collection",
            storage_location="Textile Store — Rolled Textiles",
            condition_status="Poor",
            condition_notes=(
                "Worn knots in the central field; old repairs along the border; "
                "localised colour bleed."
            ),
            inspection_days_ago=240,
            inspection_interval_days=120,
            estimated_value=760000,
            insurance_value=1100000,
            is_on_display=0,
        ),
        dict(
            accession_number="HV-0010",
            name="Rajput Portrait of Maharana Amar Singh",
            category="Painting",
            material="Opaque watercolour and gold on paper",
            origin="Mewar, India",
            period="Rajput",
            year_created="c. 1700",
            creator="Studio of the Mewar court",
            description=(
                "Equestrian portrait of the Maharana beneath a flowering tree, "
                "with a gold nimbus."
            ),
            dimensions="36 × 26 cm",
            acquisition_date="2014-01-19",
            acquisition_source="Gift of Rajiv and Meera Patel",
            storage_location="Paper Store — Bay 1",
            condition_status="Good",
            condition_notes="Minor cockling; colours stable.",
            inspection_days_ago=75,
            inspection_interval_days=180,
            estimated_value=140000,
            insurance_value=200000,
            is_on_display=1,
        ),
        dict(
            accession_number="HV-0011",
            name="Marble Head of Aphrodite",
            category="Sculpture",
            material="Marble",
            origin="Hellenistic Greece",
            period="Hellenistic",
            year_created="2nd century BCE",
            creator="Unknown sculptor",
            description=(
                "Idealised female head with a diadem, once part of a full-length "
                "cult statue."
            ),
            dimensions="H 34 cm × W 22 cm",
            acquisition_date="1957-07-08",
            acquisition_source="Excavation allotment, Athens",
            storage_location="Gallery B — Mediterranean Antiquities",
            condition_status="Fair",
            condition_notes=(
                "Surface encrustation and soluble salts; the tip of the nose was "
                "lost in antiquity."
            ),
            inspection_days_ago=130,
            inspection_interval_days=180,
            estimated_value=300000,
            insurance_value=420000,
            is_on_display=0,
        ),
        dict(
            accession_number="HV-0012",
            name="Funerary Stele of Nebet",
            category="Archaeological",
            material="Limestone",
            origin="Thebes, Egypt",
            period="New Kingdom",
            year_created="c. 1350 BCE",
            creator="Unknown Theban workshop",
            description=(
                "Round-topped stele carved with a hymn to Osiris and a seated "
                "offering scene."
            ),
            dimensions="H 52 cm × W 38 cm",
            acquisition_date="1924-06-11",
            acquisition_source="Gift of the Egypt Exploration Society",
            storage_location="Gallery B — Mediterranean Antiquities",
            condition_status="Good",
            condition_notes=(
                "Stable with light surface abrasion; the inscription remains "
                "fully legible."
            ),
            inspection_days_ago=55,
            inspection_interval_days=365,
            estimated_value=180000,
            insurance_value=240000,
            is_on_display=1,
        ),
        dict(
            accession_number="HV-0013",
            name="Art Deco Enamel Powder Compact",
            category="Jewelry",
            material="Silver, enamel and sapphire",
            origin="Paris, France",
            period="Art Deco",
            year_created="1925",
            creator="Boucheron, Paris",
            description=(
                "Octagonal compact with black champlevé enamel and a cabochon "
                "sapphire clasp, exhibited at the 1925 Exposition."
            ),
            dimensions="6.5 × 6.5 × 1.2 cm",
            acquisition_date="2018-11-30",
            acquisition_source="Purchased from a private collection, Geneva",
            storage_location="Vault 2 — Small Treasures",
            condition_status="Excellent",
            condition_notes="No visible losses; cloisonné enamel intact.",
            inspection_days_ago=20,
            inspection_interval_days=365,
            estimated_value=95000,
            insurance_value=130000,
            is_on_display=1,
        ),
        dict(
            accession_number="HV-0014",
            name="Victorian Mahogany Writing Desk",
            category="Furniture",
            material="Mahogany and brass",
            origin="London, England",
            period="Victorian",
            year_created="c. 1860",
            creator="Holland & Sons, London",
            description=(
                "Pedestal desk with a leather writing surface, nine drawers and "
                "original stamped brass handles."
            ),
            dimensions="H 78 cm × W 152 cm × D 84 cm",
            acquisition_date="1992-09-17",
            acquisition_source="Gift of the Ashworth estate",
            storage_location="Furniture Store — Ground Floor",
            condition_status="Good",
            condition_notes=(
                "Minor veneer lifting at the right drawer; brasses are original."
            ),
            inspection_days_ago=300,
            inspection_interval_days=365,
            estimated_value=45000,
            insurance_value=60000,
            is_on_display=0,
        ),
        dict(
            accession_number="HV-0015",
            name="Album of Colonial Ceylon Photographs",
            category="Photograph",
            material="Albumen prints on card",
            origin="Ceylon (Sri Lanka)",
            period="British Colonial",
            year_created="c. 1880",
            creator="Skeen & Co., Colombo",
            description=(
                "Fifty albumen views of Colombo, Kandy and Anuradhapura in a "
                "tooled morocco album."
            ),
            dimensions="Album 28 × 36 cm",
            acquisition_date="1983-04-26",
            acquisition_source="Donated by the de Silva family",
            storage_location="Photograph Store — Cold Room",
            condition_status="Poor",
            condition_notes=(
                "Silver mirroring, foxing and edge losses; the album binding is "
                "failing."
            ),
            inspection_days_ago=280,
            inspection_interval_days=180,
            estimated_value=65000,
            insurance_value=85000,
            is_on_display=0,
        ),
        dict(
            accession_number="HV-0016",
            name="Gandhara Buddha in Schist",
            category="Sculpture",
            material="Grey schist",
            origin="Gandhara",
            period="Kushan",
            year_created="3rd century CE",
            creator="Unknown",
            description=(
                "Seated Buddha with a pleated robe and halo, showing clear "
                "Greco-Buddhist modelling."
            ),
            dimensions="H 74 cm × W 48 cm",
            acquisition_date="1979-12-01",
            acquisition_source="Transferred from the Lahore Museum exchange",
            storage_location="Gallery C — Sacred Arts of Asia",
            condition_status="Good",
            condition_notes=(
                "Stable; old loss to the halo; surface cleaned in 2024."
            ),
            inspection_days_ago=90,
            inspection_interval_days=180,
            estimated_value=520000,
            insurance_value=700000,
            is_on_display=1,
        ),
        dict(
            accession_number="HV-0017",
            name="Chola Temple Lamp",
            category="Metalwork",
            material="Brass",
            origin="Tamil Nadu, India",
            period="Chola dynasty",
            year_created="12th century",
            creator="Unknown",
            description=(
                "Hanging oil lamp with a peacock finial and a chain of forty "
                "interlocking links."
            ),
            dimensions="H 62 cm (with chain)",
            acquisition_date="2003-03-14",
            acquisition_source="Purchased at auction, Chennai",
            storage_location="Gallery C — Sacred Arts of Asia",
            condition_status="Fair",
            condition_notes=(
                "Corrosion products in recessed areas; suspension chain "
                "incomplete."
            ),
            inspection_days_ago=200,
            inspection_interval_days=240,
            estimated_value=38000,
            insurance_value=50000,
            is_on_display=0,
        ),
        dict(
            accession_number="HV-0018",
            name="Bidri Hookah Base",
            category="Metalwork",
            material="Bidriware (zinc alloy with silver inlay)",
            origin="Bidar, India",
            period="Deccan Sultanate",
            year_created="17th century",
            creator="Unknown bidri workshop",
            description=(
                "Pear-shaped hookah base with silver poppy-flower inlay against "
                "a blackened ground."
            ),
            dimensions="H 19 cm × Diam. 14 cm",
            acquisition_date="2016-07-09",
            acquisition_source="Gift of the Hyderabad Heritage Trust",
            storage_location="Vault 2 — Metalwork",
            condition_status="Critical",
            condition_notes=(
                "Active white corrosion; silver inlay lifting along the base."
            ),
            inspection_days_ago=260,
            inspection_interval_days=90,
            estimated_value=52000,
            insurance_value=70000,
            is_on_display=0,
        ),
        dict(
            accession_number="HV-0019",
            name="Bhagavata Purana Folio",
            category="Painting",
            material="Pigment and gold on paper",
            origin="Guler, India",
            period="Pahari",
            year_created="c. 1780",
            creator="Guler workshop",
            description=(
                "Folio from the Bhagavata Purana showing Krishna subduing the "
                "serpent Kaliya."
            ),
            dimensions="29 × 22 cm",
            acquisition_date="2010-08-18",
            acquisition_source="Purchased from the Katoch collection",
            storage_location="Paper Store — Bay 2",
            condition_status="Fair",
            condition_notes=(
                "Tears repaired with pressure-sensitive tape; adhesive staining "
                "along the lower edge."
            ),
            inspection_days_ago=160,
            inspection_interval_days=180,
            estimated_value=110000,
            insurance_value=150000,
            is_on_display=0,
        ),
        dict(
            accession_number="HV-0020",
            name="Chinese Export Porcelain Punch Bowl",
            category="Ceramics",
            material="Porcelain",
            origin="Qing China",
            period="Qing dynasty",
            year_created="c. 1780",
            creator="Unknown",
            description=(
                "Punch bowl painted with the arms of a British merchant family "
                "and a continuous landscape frieze."
            ),
            dimensions="H 15 cm × Diam. 36 cm",
            acquisition_date="1996-05-23",
            acquisition_source="Gift of the Maritime Heritage Society",
            storage_location="Gallery D — European Decorative Arts",
            condition_status="Good",
            condition_notes="Fine crazing; no structural damage.",
            inspection_days_ago=45,
            inspection_interval_days=180,
            estimated_value=26000,
            insurance_value=35000,
            is_on_display=0,
        ),
        dict(
            accession_number="HV-0021",
            name="Ptolemaic Bronze Coin Hoard",
            category="Archaeological",
            material="Bronze",
            origin="Alexandria, Egypt",
            period="Ptolemaic",
            year_created="3rd century BCE",
            creator="Unknown mint",
            description=(
                "Forty-two bronze coins found together in a ceramic vessel, "
                "individually encapsulated for study."
            ),
            dimensions="Avg. Diam. 2.8 cm (42 coins)",
            acquisition_date="2009-02-27",
            acquisition_source="Partage of the Alexandria excavation",
            storage_location="Vault 3 — Archaeology",
            condition_status="Good",
            condition_notes=(
                "Encapsulated; stable corrosion layers preserved without cleaning."
            ),
            inspection_days_ago=70,
            inspection_interval_days=365,
            estimated_value=24000,
            insurance_value=32000,
            is_on_display=1,
        ),
        dict(
            accession_number="HV-0022",
            name="Ikat Ceremonial Textile",
            category="Textile",
            material="Handwoven cotton",
            origin="Andhra Pradesh, India",
            period="19th century",
            year_created="c. 1850",
            creator="Unknown weaver",
            description=(
                "Telugu double-ikat ceremonial cloth with a lattice of diamonds "
                "in madder red and indigo."
            ),
            dimensions="260 × 180 cm",
            acquisition_date="2019-03-08",
            acquisition_source="Gift of the Kalamkari Foundation",
            storage_location="Textile Store — Flat Textiles",
            condition_status="Excellent",
            condition_notes="Strong fibres; stored flat with acid-free interleaving.",
            inspection_days_ago=15,
            inspection_interval_days=180,
            estimated_value=18000,
            insurance_value=25000,
            is_on_display=1,
        ),
        dict(
            accession_number="HV-0023",
            name="Carved Processional Chariot Panel",
            category="Furniture",
            material="Teak",
            origin="Thanjavur, India",
            period="Maratha",
            year_created="19th century",
            creator="Unknown",
            description=(
                "Deeply carved temple chariot panel depicting a procession of "
                "musicians and dancers."
            ),
            dimensions="H 88 cm × W 140 cm × D 12 cm",
            acquisition_date="2007-10-12",
            acquisition_source="Purchased from the Thanjavur temple trust",
            storage_location="Furniture Store — Rack 4",
            condition_status="Fair",
            condition_notes=(
                "Woodworm evidence in the lower register; paint layer flaking."
            ),
            inspection_days_ago=220,
            inspection_interval_days=240,
            estimated_value=35000,
            insurance_value=45000,
            is_on_display=0,
        ),
        dict(
            accession_number="HV-0024",
            name="Memento Mori Pocket Watch",
            category="Jewelry",
            material="Gold and enamel",
            origin="Switzerland",
            period="Regency",
            year_created="c. 1820",
            creator="Breguet, Paris",
            description=(
                "Gold pocket watch with a painted enamel skull on the case and "
                "an original winding key."
            ),
            dimensions="Diam. 4.8 cm",
            acquisition_date="2020-01-24",
            acquisition_source="Purchased from the Estate of Margaret Hale",
            storage_location="Vault 2 — Small Treasures",
            condition_status="Excellent",
            condition_notes="Runs for six hours; movement serviced in 2023.",
            inspection_days_ago=25,
            inspection_interval_days=365,
            estimated_value=75000,
            insurance_value=100000,
            is_on_display=0,
        ),
        dict(
            accession_number="HV-0025",
            name="Buddhist Palm-Leaf Manuscript",
            category="Manuscript",
            material="Palm leaf and lampblack ink",
            origin="Anuradhapura, Sri Lanka",
            period="Kandyan",
            year_created="18th century",
            creator="Unknown monastery scriptorium",
            description=(
                "Palm-leaf manuscript of the Abhidhamma in Pali script, bound with "
                "original cord and wooden covers."
            ),
            dimensions="38 × 5.5 cm (each leaf)",
            acquisition_date="1986-02-09",
            acquisition_source="Gift of the Peradeniya monastic library",
            storage_location="Vault 1 — Manuscripts",
            condition_status="Poor",
            condition_notes=(
                "Delamination and insect damage; two leaves fragmented."
            ),
            inspection_days_ago=175,
            inspection_interval_days=120,
            estimated_value=48000,
            insurance_value=62000,
            is_on_display=0,
        ),
        dict(
            accession_number="HV-0026",
            name="Majolica Apothecary Jar",
            category="Ceramics",
            material="Tin-glazed earthenware",
            origin="Venice, Italy",
            period="Late Renaissance",
            year_created="c. 1600",
            creator="Unknown Venetian workshop",
            description=(
                "Cylindrical albarello painted with a strapwork cartouche and the "
                "inscription 'THERIACA'."
            ),
            dimensions="H 31 cm × Diam. 18 cm",
            acquisition_date="1991-09-05",
            acquisition_source="Gift of the Fondazione Venezia",
            storage_location="Gallery D — European Decorative Arts",
            condition_status="Good",
            condition_notes="Stable glaze with minor chips at the foot.",
            inspection_days_ago=85,
            inspection_interval_days=240,
            estimated_value=22000,
            insurance_value=30000,
            is_on_display=1,
        ),
        dict(
            accession_number="HV-0027",
            name="Sikh Battle Standard (Nishan Sahib)",
            category="Textile",
            material="Cotton and silk with metal-thread embroidery",
            origin="Punjab, India",
            period="Sikh Empire",
            year_created="19th century",
            creator="Unknown",
            description=(
                "Triangular regimental standard with embroidered Gurmukhi "
                "inscriptions and a central khanda motif."
            ),
            dimensions="120 × 85 cm",
            acquisition_date="2012-12-06",
            acquisition_source="Gift of the Punjab Heritage Society",
            storage_location="Textile Store — Flag Cabinet",
            condition_status="Critical",
            condition_notes=(
                "Heavy fracturing of the silk ground; loose metal-thread "
                "embroidery."
            ),
            inspection_days_ago=310,
            inspection_interval_days=90,
            estimated_value=90000,
            insurance_value=120000,
            is_on_display=0,
        ),
        dict(
            accession_number="HV-0028",
            name="Ancestor Figure",
            category="Sculpture",
            material="Carved hardwood with pigment",
            origin="Sepik region, Papua New Guinea",
            period="19th century",
            year_created="c. 1870",
            creator="Unknown carver",
            description=(
                "Standing ancestor figure with an elongated head, shell eyes and "
                "traces of red and white pigment."
            ),
            dimensions="H 118 cm",
            acquisition_date="1968-10-31",
            acquisition_source="Collected by the Meyer expedition",
            storage_location="Ethnographic Store — Bay 2",
            condition_status="Fair",
            condition_notes=(
                "Old insect damage stabilised; surface pigment powdery."
            ),
            inspection_days_ago=140,
            inspection_interval_days=180,
            estimated_value=160000,
            insurance_value=210000,
            is_on_display=0,
        ),
    ]

    for row in rows:
        row["last_inspection_date"] = _iso(-row.pop("inspection_days_ago"))
        row.setdefault("image_filename", None)
    return rows


# ---------------------------------------------------------------------------
# 2. Conservation records
# ---------------------------------------------------------------------------
def _conservation_rows() -> list[dict[str, Any]]:
    raw = [
        dict(
            artifact_accession="HV-0003",
            conservator_name="Dr. Ananya Iyer",
            treatment_type="Ink Corrosion Stabilisation",
            description="Consolidate flaking ink and gold leaf; rebind quire III.",
            status="In Progress",
            scheduled_offset=-12,
            completed_offset=None,
            materials_used="Japanese tissue, wheat starch paste, calcium phytate",
            cost=4200,
            notes="Paused pending humidity control in the Paper Store.",
        ),
        dict(
            artifact_accession="HV-0009",
            conservator_name="Dr. Leila Haddad",
            treatment_type="Textile Consolidation",
            description="Stabilise worn knots and secure historic repairs.",
            status="Planned",
            scheduled_offset=10,
            completed_offset=None,
            materials_used="Silk crepeline, conservation stitching",
            cost=6800,
            notes="Couching frame booked for next month.",
        ),
        dict(
            artifact_accession="HV-0018",
            conservator_name="Ravi Deshmukh",
            treatment_type="Corrosion Treatment",
            description="Remove active white corrosion and re-seat lifting silver inlay.",
            status="In Progress",
            scheduled_offset=-5,
            completed_offset=None,
            materials_used="Benzotriazole, microcrystalline wax",
            cost=1800,
            notes="Second application scheduled.",
        ),
        dict(
            artifact_accession="HV-0027",
            conservator_name="Dr. Leila Haddad",
            treatment_type="Textile Stabilisation",
            description="Support fragile silk ground before deinstallation.",
            status="Planned",
            scheduled_offset=4,
            completed_offset=None,
            materials_used="Pre-washed silk, custom mount",
            cost=3500,
            notes="High priority before the exhibition deinstall.",
        ),
        dict(
            artifact_accession="HV-0015",
            conservator_name="Sofia Almeida",
            treatment_type="Photographic Conservation",
            description="Reduce silver mirroring and rehouse the album.",
            status="On Hold",
            scheduled_offset=14,
            completed_offset=None,
            materials_used="Archival enclosures, calcium carbonate",
            cost=2100,
            notes="On hold pending funding for a cold-storage cabinet.",
        ),
        dict(
            artifact_accession="HV-0002",
            conservator_name="Dr. Kavita Menon",
            treatment_type="Pigment Consolidation",
            description="Consolidate flaking pigments and reattach the silk border.",
            status="Completed",
            scheduled_offset=-60,
            completed_offset=-45,
            materials_used="Funori, Japanese tissue",
            cost=2600,
            notes="Stable after treatment.",
        ),
        dict(
            artifact_accession="HV-0004",
            conservator_name="Dr. Leila Haddad",
            treatment_type="Silk Repair",
            description="Support shoulder splits with dyed silk crepeline.",
            status="Completed",
            scheduled_offset=-150,
            completed_offset=-130,
            materials_used="Dyed silk crepeline, conservation adhesive",
            cost=5200,
            notes="Follow-up monitoring every six months.",
        ),
        dict(
            artifact_accession="HV-0025",
            conservator_name="Dr. Ananya Iyer",
            treatment_type="Palm-Leaf Cleaning",
            description="Dry-clean and rehouse fragmented leaves.",
            status="Planned",
            scheduled_offset=20,
            completed_offset=None,
            materials_used="Soft brushes, archival folders",
            cost=1600,
            notes="Fragments require a custom sink mat.",
        ),
        dict(
            artifact_accession="HV-0007",
            conservator_name="Marco Bellini",
            treatment_type="Glaze Stabilisation",
            description="Consolidate lifting glaze at the rim; document the old repair.",
            status="Completed",
            scheduled_offset=-90,
            completed_offset=-80,
            materials_used="Paraloid B-72, Japanese tissue",
            cost=1500,
            notes="Historic restoration retained and documented.",
        ),
        dict(
            artifact_accession="HV-0011",
            conservator_name="Dr. Eleni Papadopoulos",
            treatment_type="Marble Desalination",
            description="Poultice to remove soluble salts from the encrusted surface.",
            status="In Progress",
            scheduled_offset=-8,
            completed_offset=None,
            materials_used="Paper pulp, deionised water",
            cost=3800,
            notes="Third poultice applied.",
        ),
        dict(
            artifact_accession="HV-0017",
            conservator_name="Ravi Deshmukh",
            treatment_type="Lamp Conservation",
            description="Clean corrosion products and document the chain loss.",
            status="Planned",
            scheduled_offset=30,
            completed_offset=None,
            materials_used="Thiourea-free gel, Renaissance Wax",
            cost=1200,
            notes="Gallery lighting fix also required.",
        ),
        dict(
            artifact_accession="HV-0023",
            conservator_name="Priya Nair",
            treatment_type="Wood Consolidation",
            description="Consolidate flaking paint and treat old woodworm.",
            status="On Hold",
            scheduled_offset=-30,
            completed_offset=None,
            materials_used="Paraloid B-72, conservation-grade wood filler",
            cost=2900,
            notes="Paused during monsoon humidity.",
        ),
        dict(
            artifact_accession="HV-0001",
            conservator_name="Marco Bellini",
            treatment_type="Surface Cleaning",
            description="Remove dust and stabilise the patina.",
            status="Completed",
            scheduled_offset=-120,
            completed_offset=-115,
            materials_used="Soft brushes, deionised water",
            cost=900,
            notes="Routine maintenance.",
        ),
        dict(
            artifact_accession="HV-0019",
            conservator_name="Dr. Kavita Menon",
            treatment_type="Folio Flattening",
            description="Remove tape carrier and reduce adhesive staining.",
            status="Planned",
            scheduled_offset=7,
            completed_offset=None,
            materials_used="Gellan gum, Japanese tissue",
            cost=2400,
            notes="Adhesive solubility test scheduled.",
        ),
        dict(
            artifact_accession="HV-0028",
            conservator_name="Thomas Reilly",
            treatment_type="Wood Treatment",
            description="Consolidate powdery pigment on the ancestor figure.",
            status="Planned",
            scheduled_offset=35,
            completed_offset=None,
            materials_used="Klucel G, pigment",
            cost=1800,
            notes="Pigment analysis pending.",
        ),
        dict(
            artifact_accession="HV-0016",
            conservator_name="Dr. Eleni Papadopoulos",
            treatment_type="Stone Conservation",
            description="Clean the surface and stabilise the halo loss.",
            status="Completed",
            scheduled_offset=-200,
            completed_offset=-190,
            materials_used="Deionised water, cotton swabs",
            cost=1300,
            notes="Completed without incident.",
        ),
        dict(
            artifact_accession="HV-0010",
            conservator_name="Dr. Kavita Menon",
            treatment_type="Paper Conservation",
            description="Reduce cockling and rehouse in an archival mount.",
            status="Completed",
            scheduled_offset=-70,
            completed_offset=-60,
            materials_used="Japanese tissue, wheat starch paste",
            cost=1100,
            notes="Stable in new mount.",
        ),
    ]
    for row in raw:
        row["scheduled_date"] = _iso(row.pop("scheduled_offset"))
        completed_offset = row.pop("completed_offset")
        row["completed_date"] = _iso(completed_offset) if completed_offset is not None else None
    return raw


# ---------------------------------------------------------------------------
# 3. Exhibitions
# ---------------------------------------------------------------------------
def _exhibition_rows() -> list[dict[str, Any]]:
    raw = [
        dict(
            code="EXH-2026-01",
            title="Empires of the Silk Road",
            theme="Trade, conquest and cultural exchange across Eurasia",
            description=(
                "Objects travelling from Rome to Chang'an trace the movement of "
                "goods, faith and ideas along the Silk Road."
            ),
            gallery="Gallery A & B",
            start_offset=-20,
            end_offset=60,
            curator="Dr. Meera Krishnan",
            status="Active",
            expected_visitors=24000,
            ticket_price=18.0,
        ),
        dict(
            code="EXH-2026-02",
            title="Ink & Illumination: Sacred Manuscripts",
            theme="The written word as an object of devotion",
            description=(
                "Illuminated manuscripts from Buddhist, Christian and Islamic "
                "traditions, shown in low-light cases."
            ),
            gallery="Gallery C",
            start_offset=25,
            end_offset=115,
            curator="Dr. Aditya Rao",
            status="Scheduled",
            expected_visitors=16000,
            ticket_price=16.0,
        ),
        dict(
            code="EXH-2026-03",
            title="Threads of Tradition: Textile Arts",
            theme="Fibre, dye and memory in South Asian textiles",
            description=(
                "A sensory exhibition of court carpets, ikats and ceremonial "
                "cloth, with live dye demonstrations."
            ),
            gallery="Gallery D",
            start_offset=-45,
            end_offset=30,
            curator="Dr. Leila Haddad",
            status="Active",
            expected_visitors=21000,
            ticket_price=15.0,
        ),
        dict(
            code="EXH-2025-04",
            title="Bronze & Divinity: Chola Masterworks",
            theme="Sacred bronze casting in southern India",
            description=(
                "The museum's Chola bronzes reunited with loans from three "
                "partner institutions."
            ),
            gallery="Gallery C",
            start_offset=-200,
            end_offset=-120,
            curator="Dr. Meera Krishnan",
            status="Completed",
            expected_visitors=32000,
            ticket_price=20.0,
        ),
        dict(
            code="EXH-2026-05",
            title="Fragile Light: Photography 1850–1950",
            theme="One hundred years of photographic processes",
            description=(
                "Albumen, platinum and gelatin silver prints exploring the "
                "fragility of the photographic image."
            ),
            gallery="Gallery E",
            start_offset=80,
            end_offset=170,
            curator="Sofia Almeida",
            status="Draft",
            expected_visitors=12000,
            ticket_price=14.0,
        ),
        dict(
            code="EXH-2026-06",
            title="Trade Winds: Ceramics Across Oceans",
            theme="Global trade routes seen through ceramics",
            description=(
                "Export porcelain, maiolica and regional wares reveal early "
                "global supply chains."
            ),
            gallery="Gallery D",
            start_offset=40,
            end_offset=140,
            curator="Marco Bellini",
            status="Scheduled",
            expected_visitors=18000,
            ticket_price=16.0,
        ),
    ]
    for row in raw:
        start_offset = row.pop("start_offset")
        end_offset = row.pop("end_offset")
        row["start_date"] = _iso(start_offset)
        row["end_date"] = _iso(end_offset)
        row["_window"] = _date_range(start_offset, end_offset)
    return raw


# ---------------------------------------------------------------------------
# 4. Exhibition assignments (includes deliberate conflicts / fragile loans)
# ---------------------------------------------------------------------------
def _assignment_rows() -> list[dict[str, Any]]:
    raw = [
        ("EXH-2026-01", "HV-0001", "Case A1", 1, -30, "Centrepiece of the Roman section."),
        ("EXH-2026-01", "HV-0006", "Case A3", 2, -30, "Thematic link to Indian Ocean trade."),
        ("EXH-2026-01", "HV-0016", "Case A4", 3, -28, "Gandharan crossroads section."),
        ("EXH-2026-01", "HV-0012", "Case B1", 4, -28, None),
        ("EXH-2026-01", "HV-0021", "Case B2", 5, -25, "Coins shown in a study case."),
        ("EXH-2026-01", "HV-0026", "Case B4", 6, -25, None),
        ("EXH-2026-02", "HV-0003", "Case C1", 1, -10, "Requires conservator approval before install."),
        ("EXH-2026-02", "HV-0002", "Case C2", 2, -10, "Silk border reattached in 2026."),
        ("EXH-2026-02", "HV-0025", "Case C3", 3, -8, "Fragmented leaves need custom support."),
        ("EXH-2026-02", "HV-0019", "Case C4", 4, -8, "Tape repair must be treated first."),
        ("EXH-2026-02", "HV-0008", "Case C5", 5, -6, None),
        ("EXH-2026-03", "HV-0004", "Case D1", 1, -60, "Displayed on a custom torso mount."),
        ("EXH-2026-03", "HV-0009", "Case D2", 2, -60, "Conservation couching required."),
        ("EXH-2026-03", "HV-0022", "Case D3", 3, -55, None),
        ("EXH-2026-03", "HV-0027", "Case D4", 4, -50, "Critical condition; conservator review pending."),
        ("EXH-2026-03", "HV-0010", "Case D5", 5, -50, None),
        ("EXH-2025-04", "HV-0005", "Case C1", 1, -230, None),
        ("EXH-2025-04", "HV-0013", "Case C2", 2, -230, "Small treasures case."),
        ("EXH-2025-04", "HV-0014", "Central floor", 3, -225, None),
        ("EXH-2025-04", "HV-0017", "Case C4", 4, -225, None),
        ("EXH-2026-05", "HV-0015", "Case E1", 1, -15, "Album will be shown closed, one spread digitised."),
        ("EXH-2026-05", "HV-0011", "Case E3", 2, -12, "Marble head included as a counterpoint."),
        ("EXH-2026-06", "HV-0001", "Case D1", 1, -5, "Conflict with Silk Road run must be checked."),
        ("EXH-2026-06", "HV-0005", "Case D2", 2, -5, None),
        ("EXH-2026-06", "HV-0020", "Case D3", 3, -4, None),
        ("EXH-2026-06", "HV-0026", "Case D4", 4, -4, None),
    ]
    return [
        dict(
            exhibition_code=code,
            artifact_accession=accession,
            display_case=case,
            display_order=order,
            added_date=_iso(offset),
            notes=notes,
        )
        for code, accession, case, order, offset, notes in raw
    ]


# ---------------------------------------------------------------------------
# 5. Restorations (including overdue follow-up obligations)
# ---------------------------------------------------------------------------
def _restoration_rows() -> list[dict[str, Any]]:
    raw = [
        dict(
            artifact_accession="HV-0004",
            conservation_index=6,
            restoration_type="Textile reweaving",
            description="Reweave shoulder splits and secure oxidised metal thread.",
            restorer_name="Dr. Leila Haddad",
            start_offset=-160,
            end_offset=-135,
            status="Completed",
            follow_up_required=1,
            follow_up_offset=-10,
            damage_assessment="Silk splits along both shoulders with metallic-thread loss.",
            cost=5200,
            outcome="Shoulders supported; colour match good. Follow-up overdue.",
        ),
        dict(
            artifact_accession="HV-0027",
            conservation_index=3,
            restoration_type="Silk support mounting",
            description="Phase one support of the fracturing silk ground.",
            restorer_name="Dr. Leila Haddad",
            start_offset=-20,
            end_offset=None,
            status="In Progress",
            follow_up_required=1,
            follow_up_offset=21,
            damage_assessment="Advanced silk fracturing with loose embroidery.",
            cost=2200,
            outcome="Phase one complete; phase two awaiting approval.",
        ),
        dict(
            artifact_accession="HV-0003",
            conservation_index=0,
            restoration_type="Ink consolidation",
            description="Apply calcium phytate and consolidate flaking gold.",
            restorer_name="Dr. Ananya Iyer",
            start_offset=-12,
            end_offset=None,
            status="In Progress",
            follow_up_required=1,
            follow_up_offset=-3,
            damage_assessment="Active iron-gall corrosion and gold loss.",
            cost=1800,
            outcome="Partial consolidation; follow-up overdue.",
        ),
        dict(
            artifact_accession="HV-0018",
            conservation_index=2,
            restoration_type="Silver inlay reattachment",
            description="Re-seat lifting inlay and inhibit active corrosion.",
            restorer_name="Ravi Deshmukh",
            start_offset=-40,
            end_offset=-28,
            status="Completed",
            follow_up_required=1,
            follow_up_offset=5,
            damage_assessment="Active white corrosion; silver inlay lifting.",
            cost=1600,
            outcome="Inlay secured; monitoring continues.",
        ),
        dict(
            artifact_accession="HV-0015",
            conservation_index=4,
            restoration_type="Albumen print rehousing",
            description="Rehouse fifty prints in buffered enclosures.",
            restorer_name="Sofia Almeida",
            start_offset=14,
            end_offset=None,
            status="Planned",
            follow_up_required=0,
            follow_up_offset=None,
            damage_assessment="Silver mirroring, foxing and edge losses.",
            cost=0,
            outcome=None,
        ),
        dict(
            artifact_accession="HV-0009",
            conservation_index=1,
            restoration_type="Carpet reweaving",
            description="Reweave worn knots in the central field.",
            restorer_name="Dr. Leila Haddad",
            start_offset=-75,
            end_offset=None,
            status="In Progress",
            follow_up_required=1,
            follow_up_offset=45,
            damage_assessment="Knot loss across the central field.",
            cost=3000,
            outcome="Approximately 60% of losses reworked.",
        ),
        dict(
            artifact_accession="HV-0002",
            conservation_index=5,
            restoration_type="Pigment consolidation",
            description="Consolidate flaking pigment and reattach the silk border.",
            restorer_name="Dr. Kavita Menon",
            start_offset=-65,
            end_offset=-45,
            status="Completed",
            follow_up_required=0,
            follow_up_offset=None,
            damage_assessment="Flaking pigment along the upper margin.",
            cost=2600,
            outcome="Stable; no further intervention planned.",
        ),
        dict(
            artifact_accession="HV-0011",
            conservation_index=9,
            restoration_type="Marble desalination phase two",
            description="Continue poulticing to reduce soluble salt content.",
            restorer_name="Dr. Eleni Papadopoulos",
            start_offset=-8,
            end_offset=None,
            status="In Progress",
            follow_up_required=1,
            follow_up_offset=-14,
            damage_assessment="Soluble salts causing surface loss.",
            cost=3800,
            outcome="Salt levels reduced by 40%; follow-up overdue.",
        ),
        dict(
            artifact_accession="HV-0025",
            conservation_index=7,
            restoration_type="Palm-leaf delamination repair",
            description="Reattach delaminating leaves and consolidate ink.",
            restorer_name="Dr. Ananya Iyer",
            start_offset=-50,
            end_offset=None,
            status="On Hold",
            follow_up_required=0,
            follow_up_offset=None,
            damage_assessment="Delamination and historical insect damage.",
            cost=1400,
            outcome="On hold pending a custom sink mat.",
        ),
        dict(
            artifact_accession="HV-0007",
            conservation_index=8,
            restoration_type="Glaze chip fill",
            description="Fill losses at the rim and inpaint to match.",
            restorer_name="Marco Bellini",
            start_offset=-95,
            end_offset=-80,
            status="Completed",
            follow_up_required=1,
            follow_up_offset=90,
            damage_assessment="Glaze losses at the rim.",
            cost=1500,
            outcome="Losses filled; annual review booked.",
        ),
        dict(
            artifact_accession="HV-0017",
            conservation_index=10,
            restoration_type="Brass corrosion removal",
            description="Remove corrosion and apply a protective wax coating.",
            restorer_name="Ravi Deshmukh",
            start_offset=-300,
            end_offset=-285,
            status="Completed",
            follow_up_required=0,
            follow_up_offset=None,
            damage_assessment="Localised corrosion in recessed areas.",
            cost=800,
            outcome="Cleaned; chain loss documented.",
        ),
        dict(
            artifact_accession="HV-0023",
            conservation_index=11,
            restoration_type="Woodworm treatment",
            description="Treat active galleries and consolidate flaking paint.",
            restorer_name="Priya Nair",
            start_offset=50,
            end_offset=None,
            status="Planned",
            follow_up_required=1,
            follow_up_offset=60,
            damage_assessment="Old woodworm galleries in the lower register.",
            cost=2900,
            outcome=None,
        ),
        dict(
            artifact_accession="HV-0001",
            conservation_index=12,
            restoration_type="Patina stabilisation",
            description="Stabilise the patina and remove superficial dust.",
            restorer_name="Marco Bellini",
            start_offset=-120,
            end_offset=-115,
            status="Completed",
            follow_up_required=0,
            follow_up_offset=None,
            damage_assessment="Superficial dust and handling marks.",
            cost=900,
            outcome="Stable; no further work required.",
        ),
        dict(
            artifact_accession="HV-0019",
            conservation_index=13,
            restoration_type="Tear repair",
            description="Remove tape and repair tears with Japanese tissue.",
            restorer_name="Dr. Kavita Menon",
            start_offset=7,
            end_offset=None,
            status="Planned",
            follow_up_required=0,
            follow_up_offset=None,
            damage_assessment="Tape staining and tears along the lower edge.",
            cost=2400,
            outcome=None,
        ),
        dict(
            artifact_accession="HV-0016",
            conservation_index=15,
            restoration_type="Schist surface cleaning",
            description="Dry-clean the surface and stabilise the halo loss.",
            restorer_name="Dr. Eleni Papadopoulos",
            start_offset=-200,
            end_offset=-190,
            status="Completed",
            follow_up_required=0,
            follow_up_offset=None,
            damage_assessment="Surface dirt and an old loss to the halo.",
            cost=1300,
            outcome="Cleaned and documented.",
        ),
    ]
    for row in raw:
        start_offset = row.pop("start_offset")
        end_offset = row.pop("end_offset")
        follow_up_offset = row.pop("follow_up_offset")
        row["start_date"] = _iso(start_offset)
        row["end_date"] = _iso(end_offset) if end_offset is not None else None
        row["next_follow_up_date"] = (
            _iso(follow_up_offset) if follow_up_offset is not None else None
        )
    return raw


# ---------------------------------------------------------------------------
# 6. Visitors — generated deterministically over the last 150 days
# ---------------------------------------------------------------------------
_FIRST_NAMES = (
    "Aarav", "Ananya", "Arjun", "Beatrice", "Carlos", "Chloe", "Daniel", "Divya",
    "Elena", "Emeka", "Fatima", "Felix", "Grace", "Hannah", "Hiroshi", "Ishaan",
    "Isabella", "James", "Jin", "Kavya", "Laila", "Liam", "Meera", "Mia", "Noah",
    "Olivia", "Omar", "Priya", "Rafael", "Ravi", "Sara", "Sofia", "Tariq", "Uma",
    "Victor", "Wei", "Yasmin", "Zara",
)
_LAST_NAMES = (
    "Ahmed", "Andersen", "Bose", "Chen", "Das", "De Silva", "Dubois", "Fernandes",
    "Garcia", "Gupta", "Haddad", "Hassan", "Iyer", "Johnson", "Kapoor", "Khan",
    "Kim", "Krishnan", "Lee", "Mehta", "Müller", "Nair", "Nguyen", "Patel",
    "Rao", "Rossi", "Sato", "Sharma", "Singh", "Smith", "Tanaka", "Taylor",
    "Thompson", "Wang", "Williams", "Yamamoto",
)
_COUNTRIES = (
    ("India", 45), ("United Kingdom", 12), ("United States", 10), ("France", 5),
    ("Germany", 5), ("Japan", 5), ("United Arab Emirates", 5), ("Sri Lanka", 4),
    ("Australia", 3), ("Italy", 2), ("Other", 4),
)


def _weighted(rng: random.Random, values: list[tuple[Any, int]]) -> Any:
    population = [value for value, _ in values]
    weights = [weight for _, weight in values]
    return rng.choices(population, weights=weights, k=1)[0]


def _visitor_rows(exhibitions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rng = random.Random(SEED_RANDOM)
    today = date.today()
    visitors: list[dict[str, Any]] = []
    base_by_weekday = (4, 5, 6, 6, 9, 15, 13)  # Mon … Sun

    for offset in range(-150, 0):
        visit_day = today + timedelta(days=offset)
        count = max(0, base_by_weekday[visit_day.weekday()] + rng.randint(-2, 4))

        eligible = [
            exhibition
            for exhibition in exhibitions
            if exhibition["_window"][0] <= visit_day <= exhibition["_window"][1]
        ]

        for _ in range(count):
            visitor_type = _weighted(
                rng,
                [
                    ("Individual", 34), ("Family", 18), ("Student", 12),
                    ("Senior", 9), ("Group", 7), ("Member", 12), ("Tourist", 8),
                ],
            )
            group_size = {
                "Individual": 1, "Member": 1, "Senior": 1,
                "Family": rng.randint(3, 5), "Student": rng.randint(6, 18),
                "Tourist": rng.randint(1, 2), "Group": rng.randint(8, 35),
            }[visitor_type]

            country = _weighted(rng, list(_COUNTRIES))
            age_group = _weighted(
                rng,
                [
                    ("Under 18", 12), ("18-24", 18), ("25-34", 24), ("35-44", 18),
                    ("45-54", 12), ("55-64", 9), ("65+", 7),
                ],
            )

            exhibition = rng.choice(eligible) if eligible and rng.random() < 0.62 else None
            if exhibition is not None:
                ticket_type = _weighted(
                    rng,
                    [
                        ("Special Exhibition", 55), ("General Admission", 25),
                        ("Guided Tour", 10), ("Member", 6), ("Evening Event", 4),
                    ],
                )
                unit_price = exhibition["ticket_price"]
            else:
                ticket_type = _weighted(
                    rng,
                    [
                        ("General Admission", 55), ("Guided Tour", 15),
                        ("Member", 16), ("Student Group", 8), ("Evening Event", 6),
                    ],
                )
                unit_price = 12.0 if ticket_type != "Guided Tour" else 22.0

            if visitor_type == "Member" or ticket_type == "Member":
                revenue = 0.0
            else:
                revenue = round(unit_price * group_size, 2)

            rating = None
            if rng.random() > 0.08:
                rating = _weighted(
                    rng,
                    [("5", 42), ("4", 34), ("3", 15), ("2", 6), ("1", 3)],
                )
                rating = int(rating)

            visitors.append(
                dict(
                    visit_date=visit_day.isoformat(),
                    visitor_name=f"{rng.choice(_FIRST_NAMES)} {rng.choice(_LAST_NAMES)}",
                    visitor_type=visitor_type,
                    group_size=group_size,
                    country=country,
                    age_group=age_group,
                    ticket_type=ticket_type,
                    exhibition_code=exhibition["code"] if exhibition else None,
                    satisfaction_rating=rating,
                    revenue=revenue,
                )
            )

    return visitors


# ---------------------------------------------------------------------------
# Public seeding API
# ---------------------------------------------------------------------------
def _insert(conn: sqlite3.Connection, table: str, row: dict[str, Any]) -> int:
    """Insert one row using named columns and return its primary key."""
    if table not in database.REQUIRED_TABLES:
        raise database.DatabaseError(f"Refusing to insert into unknown table: {table}")
    columns = ", ".join(f'"{column}"' for column in row)
    placeholders = ", ".join("?" for _ in row)
    cursor = conn.execute(
        f'INSERT INTO "{table}" ({columns}) VALUES ({placeholders})',
        tuple(row.values()),
    )
    return int(cursor.lastrowid)


def _current_counts(conn: sqlite3.Connection) -> dict[str, int]:
    return {
        table: int(conn.execute(f'SELECT COUNT(*) FROM "{table}";').fetchone()[0])
        for table in database.REQUIRED_TABLES
    }


def _delete_sample_data(conn: sqlite3.Connection) -> None:
    for table in _DELETE_ORDER:
        conn.execute(f'DELETE FROM "{table}";')
    conn.execute("DELETE FROM sqlite_sequence;")
    logger.info("Existing sample data removed before forced reseed.")


def seed_database(
    db_path: str | Path | None = None,
    *,
    force: bool = False,
) -> SeedReport:
    """Insert the sample museum records exactly once.

    Args:
        db_path: Optional database override (used by tests).
        force: Delete existing sample data and reseed. Use with care.

    Returns:
        A :class:`SeedReport` describing what happened.
    """
    path = Path(db_path).expanduser().resolve() if db_path else Path(config.DATABASE_PATH)

    status = database.get_database_status(path)
    if not status["exists"]:
        raise database.DatabaseError(
            "Database file not found. Run database initialization first."
        )
    if status["missing_tables"]:
        raise database.DatabaseError(
            "Database is not initialized correctly. Missing tables: "
            + ", ".join(status["missing_tables"])
        )

    artifacts = _artifact_rows()
    conservation = _conservation_rows()
    exhibitions = _exhibition_rows()
    assignments = _assignment_rows()
    restorations = _restoration_rows()
    visitors = _visitor_rows(exhibitions)

    try:
        with database.get_connection(path) as conn:
            existing = int(
                conn.execute("SELECT COUNT(*) FROM artifacts;").fetchone()[0]
            )
            if existing and not force:
                counts = _current_counts(conn)
                logger.info("Seed skipped: %s artifacts already present.", existing)
                return SeedReport(
                    seeded=False,
                    message=(
                        f"Sample data already present ({existing} artifacts). "
                        "Seeding skipped."
                    ),
                    counts=counts,
                )

            if force:
                _delete_sample_data(conn)

            accession_ids: dict[str, int] = {}
            for artifact in artifacts:
                accession = artifact["accession_number"]
                accession_ids[accession] = _insert(conn, "artifacts", artifact)

            conservation_ids: list[int] = []
            for record in conservation:
                payload = dict(record)
                artifact_id = accession_ids[payload.pop("artifact_accession")]
                payload["artifact_id"] = artifact_id
                conservation_ids.append(_insert(conn, "conservation_records", payload))

            exhibition_ids: dict[str, int] = {}
            for exhibition in exhibitions:
                payload = dict(exhibition)
                code = payload["code"]
                payload.pop("_window")
                exhibition_ids[code] = _insert(conn, "exhibitions", payload)

            for assignment in assignments:
                payload = dict(assignment)
                payload["exhibition_id"] = exhibition_ids[payload.pop("exhibition_code")]
                payload["artifact_id"] = accession_ids[payload.pop("artifact_accession")]
                _insert(conn, "exhibition_artifacts", payload)

            visitor_columns = (
                "visit_date", "visitor_name", "visitor_type", "group_size",
                "country", "age_group", "ticket_type", "exhibition_id",
                "satisfaction_rating", "revenue",
            )
            visitor_params = []
            for visitor in visitors:
                payload = dict(visitor)
                exhibition_code = payload.pop("exhibition_code")
                payload["exhibition_id"] = (
                    exhibition_ids[exhibition_code] if exhibition_code else None
                )
                visitor_params.append(tuple(payload[column] for column in visitor_columns))
            conn.executemany(
                f"INSERT INTO visitors ({', '.join(visitor_columns)}) "
                f"VALUES ({', '.join('?' for _ in visitor_columns)})",
                visitor_params,
            )

            for restoration in restorations:
                payload = dict(restoration)
                payload["artifact_id"] = accession_ids[payload.pop("artifact_accession")]
                conservation_index = payload.pop("conservation_index")
                payload["conservation_record_id"] = (
                    conservation_ids[conservation_index]
                    if conservation_index is not None
                    else None
                )
                payload["follow_up_required"] = int(payload["follow_up_required"])
                _insert(conn, "restoration_records", payload)

            counts = _current_counts(conn)
    except sqlite3.IntegrityError as exc:
        logger.exception("Sample data violates a database constraint.")
        raise database.DatabaseError(
            f"Sample data violates a database constraint: {exc}"
        ) from exc
    except sqlite3.Error as exc:
        logger.exception("Sample data could not be inserted.")
        raise database.DatabaseError(f"Sample data could not be inserted: {exc}") from exc

    logger.info("Seed complete: %s", counts)
    return SeedReport(
        seeded=True,
        message=(
            "Sample museum data loaded successfully. "
            f"{counts['artifacts']} artifacts, {counts['visitors']} visits, "
            f"{counts['exhibitions']} exhibitions."
        ),
        counts=counts,
    )
