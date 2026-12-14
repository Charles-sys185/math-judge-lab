"""Local DSPy 3.5 inference through llama.cpp with constrained label decoding."""
from pathlib import Path
import os, random
os.environ["DSPY_CACHEDIR"]=str(Path(__file__).resolve().parent/".dspy_cache")
from llama_cpp import Llama, LlamaGrammar
import dspy
from dspy import lm15
from download_model import TARGET,verify

# Keep the task and label meanings fixed. COPRO can change the reasoning instruction.
POLICY = "你要复核初审的判定是否准确。若初审对学生答案的判断合理，输出A；若初审判断有误需要纠正，输出B。只输出一个字母。"
PROPOSE = "你为数学判题质检员改进中文任务指令。写一句可执行的复核方法，使模型准确判断初审有没有批错学生的答案。不要举例，不要更改输出标签，不要输出标题、说明或分数。限60个汉字。"
PREFIX = "复核结果："
MATH_POLICY = "你是数学老师。仅根据题目评判学生答案，正确就输出“正确”，不正确就输出“错误”。"
MATH_PROPOSE = "你为中学数学老师优化批改指令。给出一句可执行的中文指令，帮助判断学生答案的数学正确性。只写一条不超过60字的方法，不要举例或抄写标题、分数。"

class LocalEngine:
    def __init__(self, seed=1213):
        if not verify(TARGET):
            raise RuntimeError("模型缺失或校验失败。运行 download_model.py 下载并校验权重。")
        self.llm=Llama(model_path=str(TARGET),n_gpu_layers=0,n_ctx=2048,n_threads=4,n_threads_batch=4,verbose=False,seed=seed)
        self.grammar=LlamaGrammar.from_string('root ::= "A" | "B"', verbose=False)
        self.math_grammar=LlamaGrammar.from_string('root ::= "正确" | "错误"',verbose=False)
        self.independent=False
        self.rng=random.Random(seed)
        self.judgments=0
        self.rewrites=[]
        self.cache={}
    def complete(self, request):
        prompt=request.messages[-1].text
        is_label=request.config.max_tokens==1
        if is_label and prompt in self.cache:
            return self.cache[prompt]
        if is_label:
            system=MATH_POLICY if self.independent else POLICY
            # Keep the candidate instruction ahead of the samples for efficient prefix reuse.
            self.judgments+=1
        else:
            system=MATH_PROPOSE if self.independent else PROPOSE
        text=(f"<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n{prompt}<|im_end|>\n"
              "<|im_start|>assistant\n<think>\n\n</think>\n\n")
        answer=self.llm.create_completion(text,temperature=request.config.temperature or 0.0,
            max_tokens=request.config.max_tokens,seed=self.rng.randint(1,2**30) if not is_label else 1213,
            stop=["<|im_end|>","\n"] if is_label else ["<|im_end|>","\n","。"],
            grammar=(self.math_grammar if self.independent else self.grammar) if is_label else None,repeat_penalty=1.0)
        out=answer["choices"][0]["text"].strip()
        if is_label and out not in (("正确","错误") if self.independent else ("A","B")):
            raise ValueError("无效标签 "+repr(out))
        usage=answer["usage"]
        response=lm15.Response(id=None,model=request.model,message=lm15.Message.assistant(out),
            finish_reason="stop" if is_label else answer["choices"][0]["finish_reason"],usage=lm15.Usage(input_tokens=usage['prompt_tokens'],
            output_tokens=usage['completion_tokens'],total_tokens=usage["total_tokens"]))
        if is_label:
            self.cache[prompt]=response
        else:
            self.rewrites.append({"request":prompt,"response":out})
        return response

def call(lm, prompt, temp=0.0, size=1):
    req=lm15.Request(model=lm.model,messages=(lm15.Message.user(prompt),),
                     config=lm15.Config(temperature=temp,max_tokens=size))
    return lm(req,cache=False).message.text

class ChineseAdapter(dspy.ChatAdapter):
    """Apply the Chinese instruction template with a fixed output prefix."""
    def __call__(self,lm,lm_kwargs,signature,demos,inputs):
        if 'proposed_instruction' in signature.output_fields:
            if 'basic_instruction' in inputs:
                context="初始指令："+inputs['basic_instruction']
            else:
                context="从低分到高分列出前一轮的候选指令，请据此生成新的改进版本：\n"+"\n".join(
                    v for v in inputs["attempted_instructions"] if not v.startswith("Prefix #"))
            proposals=[]
            for k in range(lm_kwargs.get("n",1)):
                out=call(lm,context+"\n请直接给出一条新的中文任务指令。",lm_kwargs.get('temperature',0.8),96)
                out=out.strip(' "\'“”。')
                if not out: raise ValueError('模型未能生成候选指令')
                print("生成候选",out,flush=True)
                proposals.append(dict(proposed_instruction=out,proposed_prefix_for_output_field=PREFIX))
            return proposals
        if 'validity' in signature.output_fields:
            assert set(inputs)=={'problem','student'} and not demos
            prompt=(f"{signature.instructions}\n题目：{inputs['problem']}\n学生作答：{inputs['student']}\n"
                    "这个学生的作答是否正确？\n判定：")
            return [{"validity":call(lm,prompt)}]
        assert set(inputs)=={'problem','student','initial'} and not demos
        prompt=(f"{signature.instructions}\n题目：{inputs['problem']}\n学生作答：{inputs['student']}\n"
                f"初审判定：学生作答{inputs['initial']}。\n{PREFIX}")
        return [{"decision":call(lm,prompt)}]

def setup():
    engine=LocalEngine()
    lm=dspy.BaseLM(model="local/qwen3-0.6b-q8",engine=engine,cache=False,num_retries=0)
    dspy.configure(lm=lm,adapter=ChineseAdapter(),disable_history=True)
    return engine
