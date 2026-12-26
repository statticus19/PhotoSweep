#include <stdio.h>
#include <unistd.h>
#include <string.h>
#include <stdlib.h>
int main(void) {
    const char *query=getenv("QUERY_STRING");
    const char *method=getenv("REQUEST_METHOD");
    /* Fixed diagnostic only. Never echo input, cookies, or session state. */
    if(method && !strcmp(method,"GET") && query && !strcmp(query,"probe=1")){
        printf("Content-Type: application/json\r\nCache-Control: no-store\r\n\r\n{\"gateway\":\"0.5.10\"}");
        return 0;
    }
    const char *python[] = {"/usr/bin/python3","/var/packages/Python3/target/usr/local/bin/python3","/usr/local/bin/python3",NULL};
    const char *script = "/var/packages/PhotoSweep/target/backend/gateway.py";
    if (access(script,R_OK)==0) {
        for(int i=0;python[i];++i)
            execl(python[i],python[i],"-I","-B",script,(char *)NULL);
    }
    printf("Status: 503 Service Unavailable\r\nCache-Control: no-store\r\nContent-Type: text/plain\r\n\r\nPhotoSweep backend or Python 3 unavailable.");
    return 0;
}
