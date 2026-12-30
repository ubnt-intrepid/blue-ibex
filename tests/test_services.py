import build
from build import FeatureConfig


def make_config(name, **kwargs):
    defaults = dict(
        packages=[],
        remove=[],
        services_enable=[],
        services_disable=[],
        services_global_enable=[],
        services_global_disable=[],
        set_default=None,
    )
    defaults.update(kwargs)
    return FeatureConfig(name=name, dir=None, **defaults)


def test_verb_order_within_a_feature():
    config = make_config(
        "identity",
        services_enable=["greetd.service"],
        services_disable=["kmsconvt@tty1.service"],
        services_global_enable=["oo7-daemon.service"],
        services_global_disable=["foo.service"],
        set_default="graphical.target",
    )
    assert config.service_actions() == [
        ("enable", "greetd.service"),
        ("disable", "kmsconvt@tty1.service"),
        ("global-enable", "oo7-daemon.service"),
        ("global-disable", "foo.service"),
        ("set-default", "graphical.target"),
    ]


def test_empty_feature_has_no_actions():
    assert make_config("empty").service_actions() == []
