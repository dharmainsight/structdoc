// Run in an isolated npm project with the pinned CPU build (see README).
import {getLlama} from "node-llama-cpp";
import {createHash,randomUUID} from "node:crypto";
import {readFileSync,appendFileSync,writeFileSync} from "node:fs";
const [weights,input,output]=process.argv.slice(2);
const hash=val=>createHash("sha256").update(val).digest("hex");
const modelHash=hash(readFileSync(weights));
if(modelHash!=="ac2d97712095a558e31573f62f466a3f9d93990898b0ec79d7c974c1780d524a")throw Error("Unexpected model");
const llama=await getLlama({gpu:false,build:"never"});
const model=await llama.loadModel({modelPath:weights});
const system="StructDoc の開発者として、資料を根拠に質問に答えてください。求められた値または識別子を1つだけ出力し、説明・単位・引用符・Markdownは付けないでください。資料から分からない場合は UNKNOWN と回答してください。";
writeFileSync(output,"",{flag:"wx"});
for(const row of JSON.parse(readFileSync(input,"utf8"))){
    const context=await model.createContext({contextSize:4096,threads:4});
    const sequence=context.getSequence();
    const prompt=`<|im_start|>system\n${system}<|im_end|>\n<|im_start|>user\n資料:\n${row.context}\n質問: ${row.question} /no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n`;
    const tokens=model.tokenize(prompt,true);
    if(tokens.length+64>4096)throw Error("Prompt would overflow");
    const ids=[];
    for await(const token of sequence.evaluate(tokens,{temperature:0,seed:42})){
        ids.push(token);
        if(ids.length===64)break;
    }
    const meter=sequence.tokenMeter.getState();
    const capped=ids.length===64;
    const evaluated=meter.usedInputTokens+meter.usedOutputTokens;
    if(evaluated!==tokens.length+ids.length-Number(capped))throw Error("Meter mismatch");
    const record={id:row.id,session:randomUUID(),modelHash,promptHash:hash(prompt),
        answer:model.detokenize(ids),ids,capped,input:tokens.length,output:ids.length,total:tokens.length+ids.length,meter};
    appendFileSync(output,JSON.stringify(record)+"\n");
    console.log(record.id,record.total);
    await context.dispose();
}
await model.dispose();
await llama.dispose();
