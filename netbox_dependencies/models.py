from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.urls import reverse

from netbox.models import NetBoxModel

from .choices import (
    DependencyTypeChoices, DestinationKindChoices, MediumChoices, ShapeColorChoices, ShapeKindChoices, SourceChoices,
    StateChoices,
)
from .graph import would_create_cycle


class Dependency(NetBoxModel):
    """Device `downstream` depends on device `upstream`
    (if upstream fails, the outage affects downstream)."""

    upstream = models.ForeignKey(
        to='dcim.Device',
        on_delete=models.CASCADE,
        related_name='downstream_dependencies',
        verbose_name='Upstream device',
        help_text='Parent device — its outage affects the downstream device.',
    )
    downstream = models.ForeignKey(
        to='dcim.Device',
        on_delete=models.CASCADE,
        related_name='upstream_dependencies',
        verbose_name='Downstream device',
        help_text='Dependent device.',
    )
    dependency_type = models.CharField(
        max_length=30,
        choices=DependencyTypeChoices,
        default=DependencyTypeChoices.TYPE_NETWORK,
        verbose_name='Type',
    )
    medium = models.CharField(
        max_length=20,
        choices=MediumChoices,
        default=MediumChoices.UNSPECIFIED,
        verbose_name='Medium',
        help_text='Physical medium of the link (drawn differently in the graph).',
    )
    description = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ('upstream__name', 'downstream__name')
        verbose_name = 'dependency'
        verbose_name_plural = 'dependencies'
        constraints = (
            models.UniqueConstraint(
                fields=('upstream', 'downstream'),
                name='%(app_label)s_%(class)s_unique_pair',
            ),
            models.CheckConstraint(
                condition=~Q(upstream=F('downstream')),
                name='%(app_label)s_%(class)s_no_self_dependency',
            ),
        )

    def __str__(self):
        return f'{self.downstream} ← {self.upstream}'

    def get_absolute_url(self):
        return reverse('plugins:netbox_dependencies:dependency', args=[self.pk])

    def get_dependency_type_color(self):
        return DependencyTypeChoices.colors.get(self.dependency_type)

    def get_medium_color(self):
        return MediumChoices.colors.get(self.medium)

    def clean(self):
        super().clean()
        if self.upstream_id is None or self.downstream_id is None:
            return
        if self.upstream_id == self.downstream_id:
            raise ValidationError('A device cannot depend on itself.')
        if PeerLink.between(self.upstream_id, self.downstream_id).exists():
            raise ValidationError(
                f'{self.upstream} and {self.downstream} are linked as peers (equal devices) - delete the peer link first '
                'if one of them really depends on the other.')
        edges = Dependency.objects.exclude(pk=self.pk).values_list('upstream_id', 'downstream_id')
        if would_create_cycle(edges, self.upstream_id, self.downstream_id):
            raise ValidationError(
                f'{self.upstream} already depends (directly or indirectly) on '
                f'{self.downstream} — this would create a dependency cycle.'
            )

    def reverse_direction(self):
        """Swaps upstream and downstream in place (same object: type, medium, description, tags and custom fields stay).
        Validates (cycle, peer link) and saves; raises ValidationError and leaves the object unchanged when the
        reversed link is not allowed."""
        if hasattr(self, 'snapshot'):
            self.snapshot()                       # pre-change data for the NetBox changelog
        old = (self.upstream, self.downstream)
        self.upstream, self.downstream = old[1], old[0]
        try:
            self.full_clean()
        except ValidationError:
            self.upstream, self.downstream = old
            raise
        self.save()


class DeviceStatus(models.Model):
    """Current availability state of a device (written by the Zabbix sync job or the
    ICMP poller through the API). Deliberately a plain model — high-frequency writes
    must not fill the changelog."""

    device = models.OneToOneField(
        to='dcim.Device',
        on_delete=models.CASCADE,
        related_name='dependency_status',
    )
    state = models.CharField(max_length=20, choices=StateChoices, default=StateChoices.UNKNOWN)
    source = models.CharField(max_length=20, choices=SourceChoices)
    detail = models.CharField(max_length=500, blank=True)
    fail_count = models.PositiveIntegerField(default=0)
    last_checked = models.DateTimeField()
    last_changed = models.DateTimeField()

    class Meta:
        ordering = ('device__name',)
        verbose_name = 'device status'
        verbose_name_plural = 'device statuses'

    def __str__(self):
        return f'{self.device}: {self.state}'

    def get_state_color(self):
        return StateChoices.colors.get(self.state)


class NodePosition(models.Model):
    """Manually saved position of a node on a map (Dude style). `node` is the node key in the graph:
    'd<device id>' or 'x<site id>' (cloud). The position is separate for every map
    (scope: 'all', 'site:<id>', 'region:<id>', 'map:<id>')."""

    node = models.CharField(max_length=20)
    scope = models.CharField(max_length=40)
    x = models.FloatField()
    y = models.FloatField()

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=('node', 'scope'), name='%(app_label)s_%(class)s_unique'),
        )


class DeviceLabel(models.Model):
    """The name of a device on the custom maps: the graph of a custom map shows it instead of the NetBox name (one name for all custom maps).
    The maps of locations, regions and the whole graph keep the NetBox name. The device in NetBox is not changed."""

    device = models.OneToOneField(to='dcim.Device', on_delete=models.CASCADE, related_name='dependency_label')
    name = models.CharField(max_length=60)

    def __str__(self):
        return f'{self.device} → {self.name}'


class CustomMap(NetBoxModel):
    """Custom (named) map: manually chosen devices + its own layout.
    The layout is stored in NodePosition with scope 'map:<id>'."""

    name = models.CharField(max_length=100)
    description = models.CharField(max_length=200, blank=True)
    owner = models.ForeignKey(
        to='users.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
        help_text='Who created the map (informational — maps are visible to everyone who may view them).',
    )
    devices = models.ManyToManyField(to='dcim.Device', related_name='custom_maps', blank=True)
    # locations whose cloud (and the lines to it) this map does not draw; the dependencies themselves are not touched
    hidden_sites = models.ManyToManyField(to='dcim.Site', related_name='+', blank=True)

    class Meta:
        ordering = ('name',)
        verbose_name = 'custom map'
        verbose_name_plural = 'custom maps'
        constraints = (
            models.UniqueConstraint(fields=('name',), name='%(app_label)s_%(class)s_unique_name'),
        )

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return f"{reverse('plugins:netbox_dependencies:graph')}?map={self.pk}"


@receiver(post_delete, sender=CustomMap)
def _delete_custom_map_layout(sender, instance, **kwargs):
    NodePosition.objects.filter(scope=f'map:{instance.pk}').delete()
    MapShape.objects.filter(scope=f'map:{instance.pk}').delete()           # the shapes drawn on the map (their lines go with them)


class OutageNotification(models.Model):
    """An outage episode of a root cause (device, since when, until when, maximum impact). What was sent
    where is recorded in NotificationDelivery."""

    device = models.ForeignKey(to='dcim.Device', on_delete=models.CASCADE, related_name='+')
    started_at = models.DateTimeField()
    resolved_at = models.DateTimeField(null=True, blank=True)
    peak_down = models.PositiveIntegerField(default=0)
    quiet = models.BooleanField(
        default=False, help_text='Closed because the device was suppressed: no "outage ended" message is sent.')

    class Meta:
        ordering = ('-started_at',)
        constraints = (
            models.UniqueConstraint(
                fields=('device',), condition=Q(resolved_at__isnull=True),
                name='%(app_label)s_%(class)s_one_open_per_device'),
        )

    def __str__(self):
        return f'{self.device} since {self.started_at:%Y-%m-%d %H:%M}'


class NotificationDestination(models.Model):
    """Notification destination: Teams / Slack / generic webhook. The webhook URL and the signing key are secrets —
    deliberately a plain model (not a NetBoxModel) so they never end up in the changelog."""

    name = models.CharField(max_length=100, unique=True)
    kind = models.CharField(max_length=20, choices=DestinationKindChoices, default=DestinationKindChoices.TEAMS)
    webhook_url = models.CharField(max_length=2048)
    secret = models.CharField(max_length=200, blank=True,
                              help_text='Generic webhook only: requests are signed with HMAC-SHA256 using this key.')
    enabled = models.BooleanField(default=True)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    last_ok = models.BooleanField(null=True, blank=True)
    last_error = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ('name',)

    def __str__(self):
        return self.name


class NotificationDelivery(models.Model):
    """Delivery of one message (outage / recovery) to one destination — so when one destination fails,
    only that destination is retried."""

    KIND_OUTAGE = 'outage'
    KIND_RECOVERY = 'recovery'

    episode = models.ForeignKey(to=OutageNotification, on_delete=models.CASCADE, related_name='deliveries')
    destination = models.ForeignKey(to=NotificationDestination, on_delete=models.CASCADE, related_name='deliveries')
    kind = models.CharField(max_length=10)
    sent_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=300, blank=True)

    class Meta:
        constraints = (
            models.UniqueConstraint(fields=('episode', 'destination', 'kind'), name='%(app_label)s_%(class)s_unique'),
        )

    def __str__(self):
        return f'{self.kind} -> {self.destination}'


class NotificationSettings(models.Model):
    """General notification settings editable in the UI (singleton). Values from the UI take precedence over
    PLUGINS_CONFIG (env); an empty public URL = use the value from env. Destinations are in NotificationDestination."""

    enabled = models.BooleanField(default=True)
    delay_seconds = models.PositiveIntegerField(default=120)
    notify_recovery = models.BooleanField(default=True)
    public_url = models.CharField(max_length=200, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        to='users.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    class Meta:
        verbose_name = 'notification settings'
        verbose_name_plural = 'notification settings'

    def save(self, *args, **kwargs):
        self.pk = 1   # singleton
        super().save(*args, **kwargs)


class PollerSettings(models.Model):
    """Settings of the ICMP poller, editable in the UI (singleton). The poller downloads them every cycle, so a change
    takes effect without restarting its container. Without a row the defaults are used (the threshold and staleness
    values fall back to PLUGINS_CONFIG)."""

    enabled = models.BooleanField(default=True, help_text='Off = the poller keeps reporting that it is alive but pings nothing.')
    interval_seconds = models.PositiveIntegerField(default=60)
    ping_count = models.PositiveSmallIntegerField(default=3)
    ping_timeout = models.FloatField(default=1.0)
    concurrency = models.PositiveIntegerField(default=500)
    only_in_graph = models.BooleanField(default=True)
    fail_threshold = models.PositiveSmallIntegerField(default=3)
    stale_after_seconds = models.PositiveIntegerField(default=600)
    exclude_tag = models.CharField(max_length=100, blank=True, default='no-ping')
    alert_enabled = models.BooleanField(default=True)
    alert_after_seconds = models.PositiveIntegerField(default=300)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        to='users.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    class Meta:
        verbose_name = 'poller settings'
        verbose_name_plural = 'poller settings'

    def save(self, *args, **kwargs):
        self.pk = 1   # singleton
        super().save(*args, **kwargs)


class PollerHeartbeat(models.Model):
    """The last report of one ICMP poller (a plain model: written every cycle, must not fill the changelog)."""

    name = models.CharField(max_length=100, unique=True)
    first_seen = models.DateTimeField()
    last_seen = models.DateTimeField()
    cycle_seconds = models.FloatField(null=True, blank=True)
    targets = models.PositiveIntegerField(default=0)
    reachable = models.PositiveIntegerField(default=0)
    unreachable = models.PositiveIntegerField(default=0)
    paused = models.BooleanField(default=False)
    version = models.CharField(max_length=40, blank=True)
    alerted_at = models.DateTimeField(null=True, blank=True, help_text='Set while a "poller is silent" alert is open.')

    class Meta:
        ordering = ('name',)

    def __str__(self):
        return self.name


class Poller(models.Model):
    """A registered ICMP poller. A poller that is not registered still works (it appears on the page as auto-detected and
    uses the shared settings); registering it gives it a description, a scope (sites) and its own interval / packets /
    timeout / concurrency. Empty override = the shared value. Deliberately a plain model."""

    name = models.CharField(max_length=100, unique=True, help_text='Must equal the POLLER_NAME of the container.')
    description = models.CharField(max_length=200, blank=True)
    enabled = models.BooleanField(default=True, help_text='Off: this poller keeps reporting but pings nothing.')
    sites = models.ManyToManyField(
        to='dcim.Site', blank=True, related_name='+',
        help_text='This poller pings only devices of these sites. Empty = everything not claimed by another poller.')
    interval_seconds = models.PositiveIntegerField(null=True, blank=True)
    ping_count = models.PositiveSmallIntegerField(null=True, blank=True)
    ping_timeout = models.FloatField(null=True, blank=True)
    concurrency = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('name',)

    def __str__(self):
        return self.name


class DeviceSuppression(models.Model):
    """A device that is temporarily out of the outage analysis - for example a backup device that is switched off, or a device
    in planned maintenance. While a suppression is active the device is treated as if it were up: it is not a root cause, raises
    no notification and does not degrade or take down anything. It ends at `until` (when set) or when somebody resumes it.
    Deliberately a plain model (a short-lived operational flag)."""

    device = models.OneToOneField(to='dcim.Device', on_delete=models.CASCADE, related_name='dependency_suppression')
    reason = models.CharField(max_length=200, blank=True)
    until = models.DateTimeField(null=True, blank=True, help_text='Empty = until it is resumed by hand.')
    include_dependents = models.BooleanField(
        default=False, help_text='Also ignore every device below this one (everything that depends on it).')
    created_by = models.ForeignKey(to='users.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('device__name',)
        verbose_name = 'device suppression'
        verbose_name_plural = 'device suppressions'

    def __str__(self):
        return f'{self.device} (suppressed)'

    @property
    def is_active(self):
        from django.utils import timezone
        return self.until is None or self.until > timezone.now()


class TopologyDevice(models.Model):
    """A device that was put into the topology explicitly (from the graph), so it is on the maps of its location even before it
    has any dependency. Devices that have dependencies are in the topology anyway."""

    device = models.OneToOneField(to='dcim.Device', on_delete=models.CASCADE, related_name='dependency_topology')
    created_by = models.ForeignKey(to='users.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('device__name',)
        verbose_name = 'topology device'
        verbose_name_plural = 'topology devices'

    def __str__(self):
        return f'{self.device} (in the topology)'


class PeerLink(NetBoxModel):
    """A link between two equal devices - neither depends on the other (for example two aggregation switches that are cabled together,
    each with its own uplink). It is drawn without an arrow and has no effect on the outage analysis. The pair is stored in a fixed order
    (the lower device id first), so a link exists only once whichever way it is entered."""

    device_a = models.ForeignKey(to='dcim.Device', on_delete=models.CASCADE, related_name='peer_links_a', verbose_name='Device A')
    device_b = models.ForeignKey(to='dcim.Device', on_delete=models.CASCADE, related_name='peer_links_b', verbose_name='Device B')
    medium = models.CharField(
        max_length=20, choices=MediumChoices, default=MediumChoices.UNSPECIFIED, verbose_name='Medium',
        help_text='Physical medium of the link (drawn differently in the graph).')
    description = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ('device_a__name', 'device_b__name')
        verbose_name = 'peer link'
        verbose_name_plural = 'peer links'
        constraints = (
            models.UniqueConstraint(fields=('device_a', 'device_b'), name='%(app_label)s_%(class)s_unique_pair'),
            models.CheckConstraint(condition=Q(device_a__lt=F('device_b')), name='%(app_label)s_%(class)s_ordered_pair'),
        )

    def __str__(self):
        return f'{self.device_a} ↔ {self.device_b}'

    def get_absolute_url(self):
        return reverse('plugins:netbox_dependencies:peerlink', args=[self.pk])

    def get_medium_color(self):
        return MediumChoices.colors.get(self.medium)

    @classmethod
    def between(cls, first_id, second_id):
        """The peer link between two devices (in whichever order they are given)."""
        low, high = sorted((first_id, second_id))
        return cls.objects.filter(device_a_id=low, device_b_id=high)

    def _normalize(self):
        if self.device_a_id and self.device_b_id and self.device_a_id > self.device_b_id:
            self.device_a_id, self.device_b_id = self.device_b_id, self.device_a_id      # the cached device objects follow the ids

    def clean(self):
        super().clean()
        if self.device_a_id is None or self.device_b_id is None:
            return
        if self.device_a_id == self.device_b_id:
            raise ValidationError('A device cannot be its own peer.')
        self._normalize()
        if Dependency.objects.filter(
                Q(upstream_id=self.device_a_id, downstream_id=self.device_b_id)
                | Q(upstream_id=self.device_b_id, downstream_id=self.device_a_id)).exists():
            raise ValidationError(
                f'{self.device_a} and {self.device_b} already have a dependency - a pair is either a dependency or a peer link.')
        if PeerLink.between(self.device_a_id, self.device_b_id).exclude(pk=self.pk).exists():
            raise ValidationError('These devices are linked as peers already.')

    def save(self, *args, **kwargs):
        self._normalize()
        super().save(*args, **kwargs)


class MapShape(models.Model):
    """Something drawn on one map that is not a NetBox device: a device that exists but is not monitored (or is not in
    NetBox), a note, a plain cloud with a text (a network or a thing we do not manage, "opt. prevodnik 1"), or a link to another map
    (`target`, drawn as a cloud that shows the state of that map and opens it). It has no status of its own and no effect on the outage analysis - it only documents the map.
    `scope` is the map it belongs to ('all', 'site:<id>', 'region:<id>', 'map:<id>'); its position is kept in NodePosition under the
    node key 's<id>', like the position of a device. Deliberately a plain model (drawn from the graph, not edited in lists)."""

    scope = models.CharField(max_length=40, db_index=True)
    kind = models.CharField(max_length=10, choices=ShapeKindChoices, default=ShapeKindChoices.NOTE)
    text = models.CharField(max_length=500, help_text='What is written on the shape. A device: its name on the first line, details below.')
    color = models.CharField(max_length=10, choices=ShapeColorChoices, default=ShapeColorChoices.YELLOW)
    icon = models.CharField(max_length=30, blank=True, help_text='Device shapes only: the icon (a key of the device icon set).')
    target = models.CharField(max_length=40, blank=True, help_text="Map shapes only: the map it opens ('all', 'site:<id>', 'region:<id>', 'map:<id>').")
    created_by = models.ForeignKey(to='users.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('scope', 'id')
        verbose_name = 'map shape'
        verbose_name_plural = 'map shapes'

    def __str__(self):
        return f'{self.get_kind_display()}: {self.text.splitlines()[0] if self.text else ""}'

    @property
    def node_key(self):
        return f's{self.pk}'


@receiver(post_delete, sender=MapShape)
def _delete_shape_position(sender, instance, **kwargs):
    NodePosition.objects.filter(node=f's{instance.pk}').delete()


class ShapeLink(models.Model):
    """A plain line between a shape and a device or between two shapes. No arrow, no meaning for the outage analysis."""

    shape = models.ForeignKey(to=MapShape, on_delete=models.CASCADE, related_name='links')
    device = models.ForeignKey(to='dcim.Device', on_delete=models.CASCADE, null=True, blank=True, related_name='shape_links')
    other_shape = models.ForeignKey(to=MapShape, on_delete=models.CASCADE, null=True, blank=True, related_name='+')
    medium = models.CharField(max_length=20, choices=MediumChoices, default=MediumChoices.UNSPECIFIED)
    label = models.CharField(max_length=60, blank=True, help_text='Written on the line, for example a frequency or a VLAN.')

    class Meta:
        ordering = ('id',)
        verbose_name = 'shape link'
        verbose_name_plural = 'shape links'
        constraints = (
            models.CheckConstraint(
                condition=(Q(device__isnull=False, other_shape__isnull=True) | Q(device__isnull=True, other_shape__isnull=False)),
                name='%(app_label)s_%(class)s_one_other_end'),
            models.CheckConstraint(
                condition=~Q(shape=F('other_shape')), name='%(app_label)s_%(class)s_no_self_link'),
            models.UniqueConstraint(fields=('shape', 'device'), name='%(app_label)s_%(class)s_unique_device'),
            models.UniqueConstraint(fields=('shape', 'other_shape'), name='%(app_label)s_%(class)s_unique_shape'),
        )

    def __str__(self):
        return f'{self.shape} - {self.device or self.other_shape}'

    def clean(self):
        super().clean()
        if (self.device_id is None) == (self.other_shape_id is None):
            raise ValidationError('A link joins a shape to exactly one device or one other shape.')
        if self.other_shape_id is not None:
            if self.other_shape_id == self.shape_id:
                raise ValidationError('A shape cannot be linked to itself.')
            if ShapeLink.objects.filter(shape_id=self.other_shape_id, other_shape_id=self.shape_id).exclude(pk=self.pk).exists():
                raise ValidationError('These shapes are linked already.')
