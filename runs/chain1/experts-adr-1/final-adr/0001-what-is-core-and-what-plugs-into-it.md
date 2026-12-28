# 0001 What is core, and what plugs into it

The whole thing is the product: the data model, the logic, and whatever a person sees and uses. No
part is the important one. They are kept apart so each can be done well. The core records what each
purchase contained and who or what each item was for, and works out the amounts. Reading a receipt,
talking to any outside service, and the command line or any other front end plug into it from
outside. The core never imports a plug-in; a plug-in imports the core.
