from utilities.choices import ChoiceSet


class DependencyTypeChoices(ChoiceSet):
    key = 'Dependency.dependency_type'

    TYPE_NETWORK = 'network'
    TYPE_POWER = 'power'
    TYPE_OTHER = 'other'

    CHOICES = [
        (TYPE_NETWORK, 'Network', 'blue'),
        (TYPE_POWER, 'Power', 'orange'),
        (TYPE_OTHER, 'Other', 'gray'),
    ]


class MediumChoices(ChoiceSet):
    key = 'Dependency.medium'

    ETHERNET = 'ethernet'
    OPTICAL = 'optical'
    RADIO = 'radio'
    VPN = 'vpn'
    LTE = 'lte'
    SATELLITE = 'satellite'
    UNSPECIFIED = 'unspecified'

    CHOICES = [
        (ETHERNET, 'Ethernet', 'blue'),
        (OPTICAL, 'Optical', 'orange'),
        (RADIO, 'Radio', 'cyan'),
        (VPN, 'VPN / tunnel', 'pink'),
        (LTE, 'LTE / 5G', 'teal'),
        (SATELLITE, 'Satellite', 'indigo'),
        (UNSPECIFIED, 'Unspecified', 'gray'),
    ]


class StateChoices(ChoiceSet):
    key = 'DeviceStatus.state'

    UP = 'up'
    DOWN = 'down'
    UNKNOWN = 'unknown'

    CHOICES = [
        (UP, 'Up', 'green'),
        (DOWN, 'Down', 'red'),
        (UNKNOWN, 'Unknown', 'gray'),
    ]


class SourceChoices(ChoiceSet):
    key = 'DeviceStatus.source'

    ZABBIX = 'zabbix'
    ICMP = 'icmp'

    CHOICES = [
        (ZABBIX, 'Zabbix', 'purple'),
        (ICMP, 'ICMP poller', 'cyan'),
    ]


class DestinationKindChoices(ChoiceSet):
    key = 'NotificationDestination.kind'

    TEAMS = 'teams'
    SLACK = 'slack'
    GENERIC = 'generic'

    CHOICES = [
        (TEAMS, 'Microsoft Teams (Workflow webhook)', 'blue'),
        (SLACK, 'Slack (incoming webhook)', 'green'),
        (GENERIC, 'Generic webhook (JSON)', 'gray'),
    ]


class ShapeKindChoices(ChoiceSet):
    key = 'MapShape.kind'

    DEVICE = 'device'
    NOTE = 'note'
    MAP = 'map'
    CLOUD = 'cloud'

    CHOICES = [
        (DEVICE, 'Device', 'gray'),
        (NOTE, 'Note', 'orange'),
        (CLOUD, 'Cloud', 'yellow'),
        (MAP, 'Map', 'blue'),
    ]


class ShapeColorChoices(ChoiceSet):
    """Colours of the shapes drawn on a map. `PALETTE` holds the actual colours for the light and the dark theme
    (fill, outline, text); the graph page receives it through build_graph, so the server is the only place that defines them."""

    key = 'MapShape.color'

    YELLOW = 'yellow'
    ORANGE = 'orange'
    RED = 'red'
    GREEN = 'green'
    OLIVE = 'olive'
    BLUE = 'blue'
    PURPLE = 'purple'
    GRAY = 'gray'

    CHOICES = [
        (YELLOW, 'Yellow', 'yellow'),
        (ORANGE, 'Orange', 'orange'),
        (RED, 'Red', 'red'),
        (GREEN, 'Green', 'green'),
        (OLIVE, 'Olive', 'lime'),
        (BLUE, 'Blue', 'blue'),
        (PURPLE, 'Purple', 'purple'),
        (GRAY, 'Gray', 'gray'),
    ]

    PALETTE = {
        YELLOW: {'light': {'fill': '#fff7a8', 'line': '#e3d54a', 'text': '#3b3a1a'},
                 'dark': {'fill': '#5d5a1f', 'line': '#b9ad3a', 'text': '#fbf6c8'}},
        ORANGE: {'light': {'fill': '#ffd7bd', 'line': '#f0a273', 'text': '#44291a'},
                 'dark': {'fill': '#65402a', 'line': '#d98a5b', 'text': '#ffe6d6'}},
        RED: {'light': {'fill': '#ffc9c4', 'line': '#e8857d', 'text': '#471d19'},
              'dark': {'fill': '#663029', 'line': '#d9736a', 'text': '#ffe1de'}},
        GREEN: {'light': {'fill': '#b9e3bb', 'line': '#6fbd74', 'text': '#173b1a'},
                'dark': {'fill': '#2c5a31', 'line': '#5aa660', 'text': '#dcf5de'}},
        OLIVE: {'light': {'fill': '#cfcb86', 'line': '#a29d4a', 'text': '#343210'},
                'dark': {'fill': '#575427', 'line': '#a29d4a', 'text': '#f2efc2'}},
        BLUE: {'light': {'fill': '#bcdcff', 'line': '#6aa8ec', 'text': '#15304e'},
               'dark': {'fill': '#27496f', 'line': '#5d9be0', 'text': '#dbeaff'}},
        PURPLE: {'light': {'fill': '#e2c9f4', 'line': '#b184d4', 'text': '#331a47'},
                 'dark': {'fill': '#4b3263', 'line': '#a173c8', 'text': '#f0e0fb'}},
        GRAY: {'light': {'fill': '#e6e8ec', 'line': '#aab1bd', 'text': '#2a313d'},
               'dark': {'fill': '#3a4452', 'line': '#7d8a9c', 'text': '#e3e8ef'}},
    }
