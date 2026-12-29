// Muss zu den Kennungen im WordPress-Plugin passen: "Muse Glimmer 1.5 30B" wird zu "muse-glimmer-1-5-30b"
export const kennung = (name) => name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
