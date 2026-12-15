import { loadSchool, loadToken, saveSchool, saveToken, schoolForEmail } from "./account";
import { school, scripps } from "./test/fixtures";

beforeEach(() => localStorage.clear());

test("matches an email to its school, including subdomains", () => {
  const schools = [school, scripps];
  expect(schoolForEmail("joe@ucla.edu", schools)?.slug).toBe("ucla");
  expect(schoolForEmail(" Joe@G.UCLA.edu", schools)?.slug).toBe("ucla");
  expect(schoolForEmail("joe@scrippscollege.edu", schools)?.slug).toBe("scripps");
  expect(schoolForEmail("joe@notucla.edu", schools)).toBeUndefined();
  expect(schoolForEmail("joe", schools)).toBeUndefined();
});

test("remembers the token and school", () => {
  expect(loadSchool()).toBe("ucla");
  saveSchool("ucsc");
  expect(loadSchool()).toBe("ucsc");
  saveToken("abc");
  expect(loadToken()).toBe("abc");
  saveToken(null);
  expect(loadToken()).toBeNull();
});
