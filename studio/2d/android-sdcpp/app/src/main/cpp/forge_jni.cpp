#include <jni.h>
#include <memory>
#include <string>
#include <stable-diffusion.h>
namespace {
std::string bytes(JNIEnv* e, jbyteArray b) {
    if (!b) return {};
    const auto n=e->GetArrayLength(b);
    if(n<=0||n>4096)return {};
    std::string s(static_cast<size_t>(n),'\0');
    e->GetByteArrayRegion(b,0,n,reinterpret_cast<jbyte*>(s.data()));
    if(e->ExceptionCheck()||s.find('\0')!=std::string::npos)return {};
    return s;
}
jbyteArray fail(JNIEnv* e,const char* message) {
    if(!e->ExceptionCheck()) {
        if(auto cls=e->FindClass("java/lang/IllegalStateException")) e->ThrowNew(cls,message);
    }
    return nullptr;
}
bool good(sd_status_t s){return s==SD_STATUS_OK;}
struct Access {const std::string& path;};
bool permit(const char* path, sd_dgl_file_access_t op, void* data) {
    return op==SD_DGL_FILE_READ_MODEL && path && static_cast<Access*>(data)->path==path;
}
}
extern "C" JNIEXPORT jbyteArray JNICALL
Java_com_forgestudio_sdcpp_MainActivity_generateRgb(JNIEnv* env,jclass,jbyteArray p,jbyteArray text,jint w,jint h,jlong seed) {
    try {
        auto path=bytes(env,p),prompt=bytes(env,text);
        if(path.empty()||prompt.empty()||prompt.size()>1600||
           !((w==384&&h==384)||(w==512&&(h==512||h==768)))||seed<0||seed>4294967295LL)
            return fail(env,"Invalid CPU generation options.");
        using Opt=std::unique_ptr<sd_opt_t,decltype(&sd_opt_free)>;
        Opt load(sd_ctx_opt_create(),sd_opt_free), image(sd_img_gen_opt_create(),sd_opt_free);
        if(!load||!image||!good(sd_opt_set_string(load.get(),"model_path",path.c_str()))||
           !good(sd_opt_set_int(load.get(),"n_threads",4))||
           !good(sd_opt_set_bool(load.get(),"run_once",true)))
            return fail(env,"CPU context options rejected.");
        Access policy{path};
        sd_ctx_t* rawCtx=nullptr;
        const auto contextStatus=sd_ctx_create(load.get(),&rawCtx);
        std::unique_ptr<sd_ctx_t,decltype(&sd_ctx_free)> ctx(rawCtx,sd_ctx_free);
        if(!good(contextStatus)||!ctx||!good(sd_ctx_set_file_access_callback(ctx.get(),permit,&policy)))
            return fail(env,"CPU model context unavailable.");
        if(!good(sd_opt_set_string(image.get(),"prompt",prompt.c_str()))||
           !good(sd_opt_set_int(image.get(),"width",w))||
           !good(sd_opt_set_int(image.get(),"height",h))||
           !good(sd_opt_set_int(image.get(),"seed",seed))||
           !good(sd_opt_set_int(image.get(),"sample.steps",12))||
           !good(sd_opt_set_bool(image.get(),"vae_tiling.enabled",h>=768))||
           !good(sd_opt_set_string(image.get(),"sample.method","euler")))
            return fail(env,"CPU image settings rejected.");
        sd_result_t* raw=nullptr;
        const auto status=sd_generate_image(ctx.get(),image.get(),&raw);
        std::unique_ptr<sd_result_t,decltype(&sd_result_free)> result(raw,sd_result_free);
        if(!good(status)||!result||sd_result_get_image_count(result.get())!=1)
            return fail(env,"No image; check model compatibility and available RAM.");
        const auto* t=sd_result_get_image(result.get(),0);
        const size_t expected=static_cast<size_t>(w)*h*3;
        if(!t||sd_tensor_type(t)!=SD_TENSOR_U8||sd_tensor_rank(t)!=3||sd_tensor_dim(t,0)!=3||
           sd_tensor_dim(t,1)!=w||sd_tensor_dim(t,2)!=h||sd_tensor_byte_size(t)!=expected||!sd_tensor_data(t))
            return fail(env,"Model returned an incompatible image tensor.");
        const auto out=env->NewByteArray(static_cast<jsize>(expected));
        if(out)env->SetByteArrayRegion(out,0,static_cast<jsize>(expected),static_cast<const jbyte*>(sd_tensor_data(t)));
        return out;
    }catch(...){return fail(env,"Native CPU generation failed.");}
}
