"""MCP server providing Redmine-based invoice and contractor reports."""

from importlib.metadata import PackageNotFoundError, version

try:
	__version__ = version("mcp-redmine-invoice")
except PackageNotFoundError:
	__version__ = "0.0.0"
