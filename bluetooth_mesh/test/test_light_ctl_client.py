import logging
from types import SimpleNamespace

import pytest

from bluetooth_mesh.messages.generic.light.ctl import LightCTLOpcode
from bluetooth_mesh.models.models import (
    LightCTLClient,
    LightCTLServer,
    LightCTLSetupServer,
    LightCTLTemperatureServer,
)


def _make_client():
    element = SimpleNamespace(
        index=0,
        address=0x0001,
        application=SimpleNamespace(),
        logger=logging.getLogger("test"),
    )
    client = LightCTLClient(element)
    sent = []
    expected = []

    async def fake_send_app(destination, app_index, opcode, params):
        sent.append((destination, app_index, opcode, params))

    def fake_expect_app(source, app_index, destination, opcode, params):
        expected.append((source, app_index, destination, opcode, params))
        return opcode

    async def fake_bulk_query(requests, statuses, send_interval=0.5, timeout=None):
        out = {}
        for node, req in requests.items():
            await req()
            status_opcode = statuses[node]
            out[node] = {status_opcode.name.lower(): {"ok": True}}
        return out

    client.send_app = fake_send_app
    client.expect_app = fake_expect_app
    client.bulk_query = fake_bulk_query
    return client, sent, expected


def test_ctl_server_model_ids():
    assert LightCTLServer.MODEL_ID == (None, 0x1303)
    assert LightCTLSetupServer.MODEL_ID == (None, 0x1304)
    assert LightCTLTemperatureServer.MODEL_ID == (None, 0x1306)
    assert LightCTLOpcode.LIGHT_CTL_GET in LightCTLServer.OPCODES
    assert LightCTLOpcode.LIGHT_CTL_TEMPERATURE_GET in LightCTLTemperatureServer.OPCODES


@pytest.mark.asyncio
async def test_get_ctl_uses_light_ctl_get_and_app_index():
    client, sent, expected = _make_client()
    result = await client.get_ctl([0x0004], app_index=2)
    assert result == {0x0004: {"ok": True}}
    assert sent == [(0x0004, 2, LightCTLOpcode.LIGHT_CTL_GET, {})]
    assert expected == [(0x0004, 2, None, LightCTLOpcode.LIGHT_CTL_STATUS, {})]


@pytest.mark.asyncio
async def test_set_ctl_uses_light_ctl_set_and_app_index():
    client, sent, expected = _make_client()
    result = await client.set_ctl(
        [0x0004],
        app_index=3,
        ctl_temperature=2700,
        ctl_lightness=65535,
        transition_time=0.5,
        delay=0.0,
    )
    assert result == {0x0004: {"ok": True}}
    assert len(sent) == 1
    dest, app_idx, opcode, params = sent[0]
    assert (dest, app_idx, opcode) == (0x0004, 3, LightCTLOpcode.LIGHT_CTL_SET)
    assert params["ctl_temperature"] == 2700
    assert params["ctl_lightness"] == 65535
    assert params["ctl_delta_uv"] == 0
    assert params["transition_time"] == 0.5
    assert expected == [(0x0004, 3, None, LightCTLOpcode.LIGHT_CTL_STATUS, {})]


@pytest.mark.asyncio
async def test_get_and_set_ctl_temperature_target_secondary_element_opcodes():
    client, sent, expected = _make_client()
    await client.get_ctl_temperature([0x0005], app_index=1)
    await client.set_ctl_temperature([0x0005], app_index=1, ctl_temperature=5000)
    await client.get_ctl_temperature_range([0x0004], app_index=1)

    assert [s[2] for s in sent] == [
        LightCTLOpcode.LIGHT_CTL_TEMPERATURE_GET,
        LightCTLOpcode.LIGHT_CTL_TEMPERATURE_SET,
        LightCTLOpcode.LIGHT_CTL_TEMPERATURE_RANGE_GET,
    ]
    assert [e[3] for e in expected] == [
        LightCTLOpcode.LIGHT_CTL_TEMPERATURE_STATUS,
        LightCTLOpcode.LIGHT_CTL_TEMPERATURE_STATUS,
        LightCTLOpcode.LIGHT_CTL_TEMPERATURE_RANGE_STATUS,
    ]
    assert all(e[1] == 1 for e in expected)
