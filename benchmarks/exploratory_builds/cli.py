"""Regenerate, validate, and render PX build definitions (no OCI execution)."""
import argparse
from pathlib import Path

from . import plan


def _validate_path(value):
    return Path(value)


def _extra_value(text):
    name, separator, value = text.partition("=")
    if not separator or not name or not value:
        raise argparse.ArgumentTypeError("expected NAME=VALUE")
    return name, value


def _render_values(args):
    """Assemble the attested values for one render without inventing any.

    Frozen tools consume a native donor image digest and its image ID;
    other explorers consume a base image digest and a tool binary digest.
    ``--extra`` carries any further recipe placeholder, and ``plan.render``
    rejects a value the pinned recipe does not consume.
    """
    values = {}
    if args.assembler_tool_image is not None:
        values["ASSEMBLER_TOOL_IMAGE"] = args.assembler_tool_image
    if args.tool_image_id is not None:
        values["TOOL_IMAGE_ID"] = args.tool_image_id
    for name, value in args.extra:
        if name in values:
            raise ValueError("duplicate attested value: " + name)
        values[name] = value
    return values


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    generate = commands.add_parser("generate")
    generate.add_argument("--registry", type=_validate_path, default=plan.REGISTRY)
    generate.add_argument("--output", type=_validate_path, default=plan.PLANS)

    validate = commands.add_parser("validate")
    validate.add_argument("--registry", type=_validate_path, default=plan.REGISTRY)
    validate.add_argument("--plans", type=_validate_path, default=plan.PLANS)

    render = commands.add_parser("render")
    render.add_argument("--tool", required=True)
    render.add_argument("--base-image-digest", default=None)
    render.add_argument("--tool-binary-sha256", default=None)
    render.add_argument("--assembler-tool-image", default=None,
                        help="native donor image digest for a frozen tool")
    render.add_argument("--tool-image-id", default=None,
                        help="64-hex image ID of the native donor image")
    render.add_argument("--extra", type=_extra_value, action="append", default=[],
                        metavar="NAME=VALUE",
                        help="another attested recipe placeholder (repeatable)")
    render.add_argument("--adapter-checkout", required=True)
    render.add_argument("--registry-path", required=True)
    render.add_argument("--plans", type=_validate_path, default=plan.PLANS)

    args = parser.parse_args(argv)
    if args.command == "generate":
        document = plan.generate(args.registry)
        args.output.write_text(plan.dumps(document))
        print("wrote %s" % args.output)
    elif args.command == "validate":
        loaded = plan.validate_document(args.plans, args.registry)
        print("validation PASS: %d nonqualifying build plans" % len(loaded["builds"]))
    else:
        document = plan.validate_document(args.plans)
        command = plan.render(document, args.tool, args.base_image_digest,
                              args.tool_binary_sha256, args.adapter_checkout,
                              args.registry_path,
                              extra_values=_render_values(args))
        print("\n".join(command))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
