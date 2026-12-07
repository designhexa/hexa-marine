# Data schema
`hexa-voyager-ga.json`: meta, coordinateSystem, dimensions, deckElevations, hull.stations[{index,x,ring[[y,z]…]}], houses, rooms[{id,name,deck,category,x[2],y[2],z0,height,centre,size,function}], equipment[{id,name,kind,deck,position,size,function}], navigationLights, hotspots, cameraTargets.
`hexa-voyager-hotspots.json`: hotspots[{id,name,target,position,camera{position,target},function,description,specs,image}]. Positions are Blender-frame (see MODELING_STANDARD). TypeScript types: `src/types/vessel.ts`.
