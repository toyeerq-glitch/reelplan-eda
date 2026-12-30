import {capture,locate} from '../src/eda.js';
export async function read(api) {
 const record=await capture(api);
 return {record,located:await locate(api,{snapshot:record.snapshot,ref:'R1'})};
}
