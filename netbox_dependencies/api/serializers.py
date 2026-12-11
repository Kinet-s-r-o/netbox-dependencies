import re

from dcim.api.serializers import DeviceSerializer
from dcim.models import Device
from netbox.api.serializers import NetBoxModelSerializer

from users.api.serializers import UserSerializer

from rest_framework import serializers

from ..choices import MediumChoices, ShapeColorChoices, ShapeKindChoices
from ..icons import PATHS as ICON_PATHS
from ..models import CustomMap, Dependency, MapShape, PeerLink, ShapeLink
from ..graph_data import TargetResolver


class DependencySerializer(NetBoxModelSerializer):
    upstream = DeviceSerializer(nested=True)
    downstream = DeviceSerializer(nested=True)

    class Meta:
        model = Dependency
        fields = (
            'id', 'url', 'display', 'upstream', 'downstream', 'dependency_type', 'medium',
            'description', 'tags', 'custom_fields',
            'created', 'last_updated',
        )
        brief_fields = ('id', 'url', 'display', 'upstream', 'downstream')


class CustomMapSerializer(NetBoxModelSerializer):
    owner = UserSerializer(nested=True, read_only=True, allow_null=True)
    devices = DeviceSerializer(nested=True, many=True, required=False)

    class Meta:
        model = CustomMap
        fields = (
            'id', 'url', 'display', 'name', 'description', 'owner', 'devices', 'tags', 'custom_fields',
            'created', 'last_updated',
        )
        brief_fields = ('id', 'url', 'display', 'name')


class PeerLinkSerializer(NetBoxModelSerializer):
    device_a = DeviceSerializer(nested=True)
    device_b = DeviceSerializer(nested=True)

    class Meta:
        model = PeerLink
        fields = (
            'id', 'url', 'display', 'device_a', 'device_b', 'medium', 'description', 'tags', 'custom_fields',
            'created', 'last_updated',
        )
        brief_fields = ('id', 'url', 'display', 'device_a', 'device_b')


SCOPE_PATTERN = re.compile(r'all|site:\d+|region:\d+|map:\d+')


class ShapeSerializer(serializers.ModelSerializer):
    """A shape drawn on a map (cloud / device that is not monitored / note / link to a map). Plain DRF: shapes are edited from the graph only."""

    kind = serializers.ChoiceField(choices=[c[0] for c in ShapeKindChoices.CHOICES], required=False)
    color = serializers.ChoiceField(choices=list(ShapeColorChoices.PALETTE), required=False)
    text = serializers.CharField(max_length=500, trim_whitespace=True, required=False, allow_blank=True)
    icon = serializers.CharField(max_length=30, required=False, allow_blank=True)
    target = serializers.CharField(max_length=40, required=False, allow_blank=True)
    scope = serializers.CharField(max_length=40)

    class Meta:
        model = MapShape
        fields = ('id', 'scope', 'kind', 'text', 'color', 'icon', 'target')

    def validate(self, attrs):
        attrs = super().validate(attrs)
        current = self.instance
        kind = attrs.get('kind', current.kind if current else ShapeKindChoices.NOTE)
        text = attrs.get('text', current.text if current else '')
        if kind == ShapeKindChoices.MAP:
            target = attrs.get('target', current.target if current else '')
            found = TargetResolver().resolve(target) if SCOPE_PATTERN.fullmatch(target or '') else None
            if not found:
                raise serializers.ValidationError({'target': 'Choose the map this shape opens.'})
            if target == attrs.get('scope', current.scope if current else ''):
                raise serializers.ValidationError({'target': 'A shape cannot open the map it is on.'})
            attrs['target'] = target
            if not text.strip():
                attrs['text'] = found['name']        # an empty text is the name of the map
        else:
            attrs['target'] = ''
            if not text.strip():
                raise serializers.ValidationError({'text': 'Write something on the shape.'})
        return attrs

    def validate_scope(self, value):
        if not SCOPE_PATTERN.fullmatch(value):
            raise serializers.ValidationError('Unknown map.')
        if self.instance is not None and value != self.instance.scope:
            raise serializers.ValidationError('A shape cannot move to another map.')
        return value

    def validate_icon(self, value):
        if value and value not in ICON_PATHS:
            raise serializers.ValidationError('Unknown icon.')
        return value


class ShapeLinkSerializer(serializers.ModelSerializer):
    shape = serializers.PrimaryKeyRelatedField(queryset=MapShape.objects.all())
    device = serializers.PrimaryKeyRelatedField(queryset=Device.objects.all(), required=False, allow_null=True)
    other_shape = serializers.PrimaryKeyRelatedField(queryset=MapShape.objects.all(), required=False, allow_null=True)
    medium = serializers.ChoiceField(choices=[c[0] for c in MediumChoices.CHOICES], required=False)
    label = serializers.CharField(max_length=60, required=False, allow_blank=True, trim_whitespace=True)

    class Meta:
        model = ShapeLink
        fields = ('id', 'shape', 'device', 'other_shape', 'medium', 'label')
        validators = []          # the uniqueness is checked in validate() (the generated validators demand both optional ends)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if self.instance is not None:
            # only the look of an existing line can change (the ends do not move)
            if {'shape', 'device', 'other_shape'} & set(attrs):
                raise serializers.ValidationError('The ends of a link cannot be changed - delete it and draw a new one.')
            return attrs
        shape, device, other = attrs.get('shape'), attrs.get('device'), attrs.get('other_shape')
        if (device is None) == (other is None):
            raise serializers.ValidationError('A link joins a shape to exactly one device or one other shape.')
        if device is not None and ShapeLink.objects.filter(shape=shape, device=device).exists():
            raise serializers.ValidationError('This shape is linked to that device already.')
        if other is not None:
            if other.pk == shape.pk:
                raise serializers.ValidationError('A shape cannot be linked to itself.')
            if other.scope != shape.scope:
                raise serializers.ValidationError('Both shapes must be on the same map.')
            if ShapeLink.objects.filter(shape=other, other_shape=shape).exists():
                raise serializers.ValidationError('These shapes are linked already.')
        return attrs
