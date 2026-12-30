// Sources built outside Stitch and imported through its API, so they have no
// pipeline to run. Names and colors come from sourceMeta.js.
export const IMPORTED_SOURCES = [
  {
    source: "tx",
    publisher: "Railroad Commission of Texas",
    recordDescription: "An oil or gas field",
    dataUrl:
      "https://www.rrc.texas.gov/resource-center/research/data-sets-available-for-download/",
  },
  {
    source: "la",
    publisher: "Louisiana Department of Conservation and Energy",
    recordDescription: "A field",
    dataUrl:
      "https://sonris-gis.dnr.la.gov/arcgis/rest/services/DNRSvc/OC/MapServer",
  },
  {
    source: "wy",
    publisher: "Wyoming State Geological Survey",
    recordDescription: "A field",
    dataUrl: "https://portal.wsgs.wyo.gov/ags/rest/services/OilGas",
  },
  {
    source: "co",
    publisher: "Colorado Energy and Carbon Management Commission",
    recordDescription: "A field",
    dataUrl:
      "https://ecmc.colorado.gov/data-maps-reports/downloadable-data-documents",
  },
  {
    source: "nd",
    publisher: "North Dakota Department of Mineral Resources",
    recordDescription: "A field",
    dataUrl: "https://gis.dmr.nd.gov/dmrpublicservices/rest/services",
  },
  {
    source: "nm",
    publisher: "New Mexico Oil Conservation Division",
    recordDescription: "A pool (New Mexico reports by pool, not by field)",
    dataUrl: "https://www.emnrd.nm.gov/ocd/ocd-data/",
  },
  {
    source: "ca",
    publisher: "California Geologic Energy Management Division",
    recordDescription: "A field",
    dataUrl: "https://gis.conservation.ca.gov/server/rest/services",
  },
  {
    source: "ak",
    publisher: "Alaska Oil and Gas Conservation Commission",
    recordDescription: "A field or pool",
    dataUrl: "https://www.commerce.alaska.gov/web/aogcc/Data/PoolStatistics",
  },
  {
    source: "pa",
    publisher:
      "Pennsylvania DCNR (fields) and Department of Environmental Protection (wells)",
    recordDescription: "A field",
    dataUrl: "https://newdata-padep-1.opendata.arcgis.com",
  },
  {
    source: "oh",
    publisher: "Ohio Department of Natural Resources",
    recordDescription: "A field",
    dataUrl:
      "https://gis-odnr.opendata.arcgis.com/documents/225636aca8af486aabec3e94389b3414/about",
  },
  {
    source: "ut",
    publisher: "Utah Division of Oil, Gas and Mining",
    recordDescription: "A field",
    dataUrl: "https://gis.utah.gov/products/sgid/energy/oil-gas-fields/",
  },
  {
    source: "ok",
    publisher:
      "Oklahoma Geological Survey (fields) and Oklahoma Corporation Commission (wells)",
    recordDescription: "A field",
    dataUrl: "https://ou.edu/ogs/maps/geologicmaps",
  },
  {
    source: "wv",
    publisher: "West Virginia Geological and Economic Survey",
    recordDescription: "Not decided yet (no data has been prepared)",
    dataUrl: "https://www.wvgs.wvnet.edu/www/datastat/datastat.htm",
  },
  {
    source: "boem",
    publisher:
      "Bureau of Ocean Energy Management and BSEE (federal Gulf waters)",
    recordDescription: "A field",
    dataUrl: "https://www.data.bsee.gov/Main/FieldReserves.aspx",
  },
  {
    source: "bra",
    publisher:
      "Agência Nacional do Petróleo, Gás Natural e Biocombustíveis (ANP)",
    recordDescription: "A field under contract",
    dataUrl:
      "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/fase-de-desenvolvimento-e-producao",
  },
  {
    source: "irq",
    publisher: "EITI Iraq (fields) and Wikidata (locations)",
    recordDescription: "A field",
    dataUrl: "https://eiti.org/documents/iraq-2023-eiti-report",
  },
  {
    source: "nga",
    publisher: "Jonah Rexer (research dataset, hosted by ICPSR)",
    recordDescription: "A field",
    dataUrl: "https://doi.org/10.3886/E205901V1",
  },
  {
    source: "mex",
    publisher:
      "Mexico's former regulator CNH, now through the energy ministry (SENER)",
    recordDescription: "A field",
    dataUrl: "https://hidrocarburos.energia.gob.mx/estadisticas/",
  },
  {
    source: "sk",
    publisher: "Government of Saskatchewan",
    recordDescription: "A pool (Saskatchewan reports by pool, not by field)",
    dataUrl:
      "https://gis.saskatchewan.ca/egis/rest/services/economy/Petroleum/MapServer",
  },
  {
    source: "kaz",
    publisher: "e-Qazyna, Kazakhstan's state subsoil platform",
    recordDescription: "A field with a production area",
    dataUrl: "https://minerals.e-qazyna.kz/ru/contracts-map",
  },
  {
    source: "mb",
    publisher: "Government of Manitoba",
    recordDescription: "A field",
    dataUrl: "https://www.gov.mb.ca/iem/petroleum/gis/",
  },
  {
    source: "usgs",
    publisher: "US Geological Survey (yearbook chapters for nine countries)",
    recordDescription: "A main field named in a country's chapter",
    dataUrl: "https://pubs.usgs.gov/myb/vol3/",
  },
  {
    source: "mt",
    publisher: "Montana Board of Oil and Gas Conservation",
    recordDescription: "A field",
    dataUrl: "https://bogfiles.dnrc.mt.gov/",
  },
  {
    source: "natc",
    publisher:
      "US Department of Energy (NATCARB atlas: 31 states, federal waters and four Canadian provinces)",
    recordDescription: "A field in one state or province",
    dataUrl: "https://edx.netl.doe.gov/dataset/natcarb-oilgas-v1502",
  },
  {
    source: "eia",
    publisher: "US Energy Information Administration (basins in 31 states)",
    recordDescription: "A field in one state",
    dataUrl: "https://www.eia.gov/maps/oil-naturalgas.php",
  },
  {
    source: "mi",
    publisher:
      "Michigan Department of Environment, Great Lakes, and Energy (EGLE)",
    recordDescription: "A field, with its pools in every formation",
    dataUrl: "https://gis-egle.hub.arcgis.com/",
  },
  {
    source: "ks",
    publisher: "Kansas Geological Survey",
    recordDescription: "A field",
    dataUrl: "https://www.kgs.ku.edu/Magellan/Field/index.html",
  },
  {
    source: "ny",
    publisher: "New York State Department of Environmental Conservation",
    recordDescription: "A field",
    dataUrl: "https://data.ny.gov/d/szye-wmt3",
  },
  {
    source: "fl",
    publisher: "Florida Department of Environmental Protection",
    recordDescription: "A field",
    dataUrl: "https://floridadep.gov/water/oil-gas/content/oil-and-gas-data",
  },
  {
    source: "ont",
    publisher: "Land Information Ontario",
    recordDescription: "A pool (Ontario reports by pool, not by field)",
    dataUrl:
      "https://ws.lioservices.lrc.gov.on.ca/arcgis2/rest/services/LIO_OPEN_DATA/LIO_Open08/MapServer",
  },
  {
    source: "col",
    publisher: "Agencia Nacional de Hidrocarburos (ANH), Colombia",
    recordDescription: "A field",
    dataUrl: "https://www.datos.gov.co/d/fdvb-hsrf",
  },
  {
    source: "gbr",
    publisher: "North Sea Transition Authority (NSTA), United Kingdom",
    recordDescription: "A field",
    dataUrl:
      "https://services-eu1.arcgis.com/OZMfUznmLTnWccBc/arcgis/rest/services",
  },
  {
    source: "aus",
    publisher: "The states of Western Australia, Queensland and Victoria",
    recordDescription: "A field, or a group of fields reported together",
    dataUrl:
      "https://catalogue.data.wa.gov.au/dataset/oil-and-gas-fields-dmirs-089",
  },
  {
    source: "ita",
    publisher: "Italy's environment and energy ministry (UNMIG)",
    recordDescription: "A field",
    dataUrl: "https://unmig.mase.gov.it",
  },
  {
    source: "arg",
    publisher: "Secretaría de Energía, Argentina",
    recordDescription: "A field",
    dataUrl:
      "http://datos.energia.gob.ar/dataset/produccion-hidrocarburos-yacimientos",
  },
  {
    source: "eiti",
    publisher:
      "EITI International Secretariat, from the reports of Gabon, the Republic of the Congo and Chad",
    recordDescription: "A field, or a group of fields reported together",
    dataUrl: "https://eiti.org",
  },
  {
    source: "rus",
    publisher:
      "Russia's state register of mineral deposits (Rosgeolfond), from the Vernadsky State Geological Museum's copy",
    recordDescription: "A field",
    dataUrl: "https://reports.geologyscience.ru/kadastr.php",
  },
  {
    source: "aapg",
    publisher:
      "AAPG Datapages (M. K. Horn's list), updated by James Cust, David Mihalyi and Alexis Rivera-Ballesteros",
    recordDescription: "A giant field, about 500 million barrels or more",
    dataUrl:
      "https://www.arcgis.com/home/item.html?id=06e2ad891f1648259fb9dc7e6033f9a5",
  },
  {
    source: "cia",
    publisher:
      "US Central Intelligence Agency, scanned by the Library of Congress",
    recordDescription: "A field named on a printed map of April 2007",
    dataUrl: "https://www.loc.gov/item/2007631392/",
  },
];
