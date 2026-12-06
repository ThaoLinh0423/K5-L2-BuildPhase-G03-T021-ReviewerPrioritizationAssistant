export const modes=['SEQUENTIAL','STANDARD','SAFETY']
export const classes=['person','rider','bike','motor','car','truck','bus','traffic light','traffic sign','train']
export const reasons=['MISSING','EXTRA','CLASS','LOOSE']
export const colors={OK:'#888888',MISSING:'#D55E00',EXTRA:'#E69F00',CLASS:'#0072B2',LOOSE:'#CC79A7'}
export const clone=x=>JSON.parse(JSON.stringify(x))
