"""Independent, test-only parsers for native host metadata."""

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

import yaml


class UniqueSafeLoader(yaml.SafeLoader):
    """Reject duplicate metadata keys instead of silently taking the last one."""


def _unique_mapping(loader, node, deep=False):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in result:
            raise yaml.constructor.ConstructorError(
                None, None, "Duplicate metadata key: {}".format(key), key_node.start_mark)
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueSafeLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _unique_mapping)


def load_yaml(text):
    return yaml.load(text, Loader=UniqueSafeLoader)


def frontmatter(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "---":
        raise ValueError("Missing native metadata: {}".format(path))
    end = lines.index("---", 1)
    result = load_yaml("\n".join(lines[1:end]))
    if not isinstance(result, dict):
        raise ValueError("Native metadata must be a mapping: {}".format(path))
    return result
