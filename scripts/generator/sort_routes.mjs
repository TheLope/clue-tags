// Puts each tier's routes in order. Run it with python scripts/generate_unmaxed.py --sort-routes.

import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { serialiseRoutes } from "./file_formats.js";
import { data, root, routesByTier, routesPath, tiers } from "./load.mjs";

for (const tier of tiers) writeFileSync(join(root, routesPath(tier)), serialiseRoutes(routesByTier[tier], data.teleports));
console.log("Sorted the routes.");
