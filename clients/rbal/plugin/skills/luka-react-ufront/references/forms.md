---
description: 'Use when creating or changing a form, an input or a form validation: the base Input, hookForm (FormWrapper, InputField, yup validations with translated errors) and one subfolder per form in components/forms.'
paths:
  - 'src/components/input/**'
  - 'src/components/hookForm/**'
  - 'src/components/forms/**'
---

# Forms

Forms use react-hook-form and yup. All the folders below are in `src/components`, so `components.md` applies to them too.

## Layout

```text
components/
  input/
    Input.tsx              base input: every prop passed explicitly, no react-hook-form
  hookForm/
    formWrapper/
      FormWrapper.tsx      the <form>: provides the form, handles submit, optional submit button
      SubmitButton.tsx     the submit button; the only part that reads isSubmitting
    inputField/
      InputField.tsx       Input connected to the form with useController
    selectField/           Select connected to the form; stores the option's id
    checkboxField/         Checkbox connected to the form; stores a boolean
    validations/
      loginForm.ts         createLoginFormSchema: the yup schema of LoginForm
  forms/
    loginForm/
      LoginForm.tsx
      styles.ts
      types.ts             LoginFormValues, LoginFormProps, ...
      useLoginForm.ts      only when the logic is longer than 20 lines
      index.ts
```

## Input and InputField

- `Input` is the base input. It takes all its props explicitly (value, change handler, `errorMessage`, `isInvalid`, ...) and doesn't use react-hook-form. Use it directly only outside forms.
- `InputField` is the input of forms. It reads its field and validation state from `FormWrapper` with `useController` and renders `Input` with them. A form passes only `name` and the props that aren't form state:

```tsx
<InputField name="username" placeholder={tr(loginForm.usernamePlaceholder)} />
```

## FormWrapper

- Every form renders its fields inside `FormWrapper`. It's generic over the form values and takes `form` (the `useForm` result), `children` and an optional `buttonProps`.
- It renders the `<form noValidate>` element (yup validates, not the browser) and provides the form to its children through `FormProvider`. Passing `{...form}` to `FormProvider` is the one allowed spread, because react-hook-form requires it.
- The submit button:
  - With `buttonProps` (`Button` props except `isDisabled`, `isLoading` and `onClick`, plus `onSubmit`, e.g. `{ text, onSubmit }`), `FormWrapper` renders the button itself. A click runs `form.handleSubmit(onSubmit)`, and the button shows loading while `isSubmitting`.
  - To keep it loading during the request, return the mutation's promise from `onSubmit`: `(values) => mutateAsync(values).then(onSuccess, onError)`.
  - Without `buttonProps`, render your own `Button` inside `FormWrapper`, with `onClick={form.handleSubmit(onSubmit)}`.
- Performance: only the field you type in re-renders. Keep it that way: never read `form.formState` or call `watch()` in the component that calls `useForm`, since that re-renders the whole form. Read form state in small child components with `useFormState` or `useWatch`.

## Validations

- Each form's yup schema lives in `hookForm/validations/`, in a file named after the form (`loginForm.ts`).
- Error messages are always translated. The file exports a function that takes `tr` and builds the schema, typed with the form values:

```ts
import { TrFunction } from '@rbal-modern-luka/luka-portal-shell';
import { object, ObjectSchema, string } from 'yup';
import { common } from '~/i18n/common';
import { LoginFormValues } from '../../forms/loginForm/types';

export const createLoginFormSchema = (tr: TrFunction): ObjectSchema<LoginFormValues> =>
  object({
    username: string().required(tr(common.required)),
  });
```

- The form passes it to `useForm<LoginFormValues>` as `yupResolver(createLoginFormSchema(tr))`.
- The messages live in `src/i18n/` like all text: shared ones (e.g. `required`) in `common.ts`, the others in the form's file (`loginForm.ts`).

## Forms

- Every form lives in `forms/`, even if only one page uses it, in a subfolder named after it in camelCase (`loginForm/`).
- It has the files `components.md` requires, its values type in `types.ts` (`LoginFormValues`), and `useLoginForm.ts` when its logic is longer than 20 lines.
