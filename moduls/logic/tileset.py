from libs.Tileset import TileSet as _TileSet, load_images


class TileSet(_TileSet):
    def __init__(self):
        super().__init__(autorotate_tile=True)
        self.functions = {}
        self.function_last_id = 0

    def _load_data(self, data):
        super()._load_data(data)
        self.state_families = {}
        for family in data.get("state_families", []):
            states = tuple(family["states"])
            if len(states) != 2 or len(set(states)) != 2:
                raise ValueError("A binary state family needs two distinct tile keys")
            for index, key in enumerate(states):
                prop = self._properties[key]
                if "states" in prop:
                    raise ValueError(f"Overlapping state families for {key}")
                self.state_families[key] = states
                prop.update(states=states, op=family["op"], input=family["input"],
                            output=family["output"], value=index)
                if family.get("toggle"):
                    prop["on_click"] = f"switch({states[1-index]!r})"
        self.line_tiles = data.get("magic_line")
        self.function_config = data.get("functions")
        if self.function_config:
            self.function_colors = load_images(self.path, self.function_config["colors"])

    def new_function(self, name, field):
        index = self.function_last_id
        fid = f"func_{name}_{index}"
        template = self.get_properties(self.function_config["template"])
        func = dict(name=name, field=field, label=f"Func: {name}", input=template["input"],
                    output=template["output"], color_num=index, is_function=True, fid=fid)
        self.add_function_data(func)
        return func

    def add_function_data(self, func):
        config = self.function_config
        color = self.function_colors[func["color_num"] % len(self.function_colors)]
        images = [self.get_tile_image((config["template"], i)).copy() for i in range(4)]
        for image in images:
            image.blit(color, config["offset"])
        fid = func["fid"]
        self.function_last_id = max(self.function_last_id, func["color_num"] + 1)
        self.functions[fid] = func
        self.add_tile(fid, images, func)
        next(g for g in self.groups if g["title"] == config["group"])["tiles"].append(fid)

    def __getstate__(self):
        state = super().__getstate__()
        state.pop("function_colors", None)
        return state

    def __setstate__(self, state):
        super().__setstate__(state)
        self.functions = {}
        self.function_last_id = 0
        for func in state["functions"].values():
            self.add_function_data(func)


TileSet_ = TileSet
