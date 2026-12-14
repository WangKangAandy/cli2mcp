import asyncio
import sys
from pathlib import Path
import pytest

from cli2mcp.config import CLIConfig


def test_service_is_reusable_without_mcp_and_preserves_cli_binding(tmp_path):
    import cli2mcp
    assert (Path(cli2mcp.__file__).parent/'service.py').exists(), 'transport-independent execution service missing'
    from cli2mcp.service import ExecutionService
    a=CLIConfig('alpha',sys.executable,'first',prefix_args=('-c','import sys;print("A",sys.argv[1:])'))
    b=CLIConfig('beta',sys.executable,'second',prefix_args=('-c','import sys;print("B",sys.argv[1:])'))
    async def run():
        service=ExecutionService((a,b))
        first=await service.execute('first',['a b'])
        second=await service.execute('second',['c d'])
        assert first.stdout.strip()=="A ['a b']"
        assert second.stdout.strip()=="B ['c d']"
        with pytest.raises(ValueError):await service.execute('first',{'args':[]})
        with pytest.raises(ValueError):await service.execute('first',[12])
        with pytest.raises(KeyError):await service.execute('absent',[])
    asyncio.run(run())
