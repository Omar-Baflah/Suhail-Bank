import json

from bridge import dispatch
from dify_plugin import Tool


class DescribeDatasetTool(Tool):
    def _invoke(self, tool_parameters: dict):
        result = dispatch("describe_dataset", tool_parameters)
        yield self.create_json_message(result)
        yield self.create_text_message(json.dumps(result, ensure_ascii=False))
