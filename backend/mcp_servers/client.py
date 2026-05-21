"""
DisaAgent - MCP Client
Provides a unified interface for agents to invoke tools via MCP protocol.

This client acts as the bridge between LangChain agents and MCP servers,
translating function calls into MCP tool invocations.
"""

import json
from typing import Any, Dict
from mcp_servers.registry import get_mcp_registry, MCPToolDefinition

# Import actual tool implementations
from agents.energia_agent import (
    calcular_ahorro_energetico,
    preparar_contrato_energia,
    consultar_tarifas_disponibles,
)
from agents.logistica_agent import (
    registrar_paquetes,
    confirmar_entrega_paquete,
    consultar_estado_paquete,
    gestionar_devolucion,
    listar_paquetes_pendientes,
)
from agents.soporte_agent import (
    procesar_recarga,
    activar_pin_digital,
    buscar_en_manuales,
    consultar_catalogo_productos,
)


# Tool implementation map (MCP tool name → LangChain tool)
_TOOL_IMPLEMENTATIONS = {
    # Energy
    "calcular_ahorro_energetico": calcular_ahorro_energetico,
    "preparar_contrato_energia": preparar_contrato_energia,
    "consultar_tarifas_disponibles": consultar_tarifas_disponibles,
    # Logistics
    "registrar_paquetes": registrar_paquetes,
    "confirmar_entrega_paquete": confirmar_entrega_paquete,
    "consultar_estado_paquete": consultar_estado_paquete,
    "gestionar_devolucion": gestionar_devolucion,
    "listar_paquetes_pendientes": listar_paquetes_pendientes,
    # Support/Catalog
    "procesar_recarga": procesar_recarga,
    "activar_pin_digital": activar_pin_digital,
    "buscar_en_manuales": buscar_en_manuales,
    "consultar_catalogo_productos": consultar_catalogo_productos,
}


class MCPClient:
    """
    MCP Client for DisaAgent.
    
    Implements the client side of the Model Context Protocol,
    providing tool discovery and invocation capabilities.
    
    In production, this would communicate with MCP servers via stdio/SSE transport.
    For this MVP, it uses in-process invocation with the same protocol interface.
    """

    def __init__(self):
        self.registry = get_mcp_registry()

    async def list_tools(self, server_name: str = None) -> list:
        """
        MCP Protocol: tools/list
        Discover available tools from MCP servers.
        """
        return self.registry.list_tools(server_name)

    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """
        MCP Protocol: tools/call
        Invoke a tool on the appropriate MCP server.
        
        Args:
            tool_name: Name of the tool to invoke
            arguments: Tool arguments matching the input schema
            
        Returns:
            Tool execution result
        """
        # Verify tool exists in registry
        tool_def = self.registry.get_tool(tool_name)
        if not tool_def:
            return {
                "error": f"Tool '{tool_name}' not found in MCP registry",
                "available_tools": [t["name"] for t in self.registry.list_tools()],
            }

        # Get the implementation
        implementation = _TOOL_IMPLEMENTATIONS.get(tool_name)
        if not implementation:
            return {
                "error": f"No implementation found for tool '{tool_name}'",
                "server": tool_def.server_name,
            }

        # Execute the tool (MCP protocol: tools/call)
        try:
            result = implementation.invoke(arguments)
            return {
                "content": result,
                "tool_name": tool_name,
                "server": tool_def.server_name,
                "is_error": False,
            }
        except Exception as e:
            return {
                "content": {"error": str(e)},
                "tool_name": tool_name,
                "server": tool_def.server_name,
                "is_error": True,
            }

    async def get_server_info(self, server_name: str) -> Dict[str, Any] | None:
        """
        MCP Protocol: server/info
        Get information about a specific MCP server.
        """
        server = self.registry.get_server(server_name)
        if not server:
            return None
        return {
            "name": server.name,
            "description": server.description,
            "domain": server.domain,
            "status": server.status,
            "protocol_version": "2024-11-05",
            "capabilities": {
                "tools": {"listChanged": True},
            },
        }


# Singleton client
_client = None


def get_mcp_client() -> MCPClient:
    """Get the singleton MCP client."""
    global _client
    if _client is None:
        _client = MCPClient()
    return _client
