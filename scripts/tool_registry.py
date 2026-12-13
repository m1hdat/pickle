"""Two allowlisted read-only functions; definitions only, no model integration."""
from pydantic import ValidationError

from scripts.helpdesk_tools import check_inventory, lookup_order, result
from scripts.schemas import CheckInventoryArgs, LookupOrderArgs

TOOL_REGISTRY = {
    'lookup_order': {'handler': lookup_order, 'schema': LookupOrderArgs, 'read_only': True,
                     'description': 'Tra đơn chỉ đọc bằng order_id và phone của người mua; không khớp thì không tiết lộ đơn.'},
    'check_inventory': {'handler': check_inventory, 'schema': CheckInventoryArgs, 'read_only': True,
                        'description': 'Tra tồn kho giả lập theo sku hoặc product_name; lọc color, size, thickness_mm. Trả gợi ý khi chưa rõ lựa chọn.'},
}


def _compact_schema(value):
    if isinstance(value, dict):
        return {key: _compact_schema(child) for key, child in value.items()
                if key != 'title' and not (key == 'default' and child is None)}
    if isinstance(value, list):
        return [_compact_schema(child) for child in value]
    return value


FUNCTION_DEFINITIONS = [
    {'type': 'function', 'function': {'name': name, 'description': tool['description'],
                                     'parameters': _compact_schema(tool['schema'].model_json_schema())}}
    for name, tool in TOOL_REGISTRY.items()
]


def execute_tool(name, arguments):
    """Validate names/arguments before dispatch; never execute arbitrary code."""
    tool = TOOL_REGISTRY.get(name) if isinstance(name, str) else None
    if tool is None:
        return result(False, 'UNKNOWN_TOOL', hint='Chỉ dùng lookup_order hoặc check_inventory.')
    try:
        args = (tool['schema'].model_validate_json(arguments) if isinstance(arguments, str)
                else tool['schema'].model_validate(arguments))
    except ValidationError:
        return result(False, 'INVALID_ARGUMENTS', hint='Cung cấp đúng các tham số trong schema của tool, không thêm trường khác.')
    try:
        return tool['handler'](**args.model_dump())
    except Exception:
        # Final boundary: no internal exception text, paths or customer values escape.
        return result(False, 'TOOL_ERROR', hint='Không thể tra cứu lúc này; vui lòng thử lại sau.')
