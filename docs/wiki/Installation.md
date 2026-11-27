# Installation

## HACS

1. [Add the repository to HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=bardlaabs&repository=ha-comfort-advisor&category=integration) (or HACS, three dots, Custom repositories, `https://github.com/bardlaabs/ha-comfort-advisor`, type Integration).
2. Download Comfort Advisor and restart Home Assistant.
3. [Add the integration](https://my.home-assistant.io/redirect/config_flow_start/?domain=comfort_advisor), or Settings, Devices & services, Add integration, Comfort Advisor.
4. Pick your entities. Only an indoor source (thermostat or indoor sensors) and an outdoor source (outdoor sensor or weather entity) are required.

## Manual

Copy `custom_components/comfort_advisor` to `config/custom_components/`, restart, add the integration.

## Blueprints

- [Announce recommendation](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbardlaabs%2Fha-comfort-advisor%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fcomfort_advisor%2Fannounce_recommendation.yaml)
- [Door or window open while heat/AC is on](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fbardlaabs%2Fha-comfort-advisor%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fcomfort_advisor%2Fopen_while_system_on.yaml)

## Changing entities later

Settings, Devices & services, Comfort Advisor, Configure, Change entities. The integration reloads itself.
